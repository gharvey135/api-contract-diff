"""Walk two dereferenced OpenAPI documents and emit a flat list of classified changes.

Traversal order: paths -> operations -> parameters, request body, responses -> schemas.
Schemas are walked recursively through ``properties`` and ``items``. Every change carries a
rule id from ``rules.py``; severity is looked up there, never decided here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from api_contract_diff.rules import Rule, Severity, rule

HTTP_METHODS = ("get", "put", "post", "delete", "options", "head", "patch", "trace")
REQUEST = "request"
RESPONSE = "response"


@dataclass
class Change:
    rule_id: str
    location: str
    message: str
    old: Any = None
    new: Any = None

    @property
    def rule(self) -> Rule:
        return rule(self.rule_id)

    @property
    def severity(self) -> Severity:
        return self.rule.severity

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule": self.rule_id,
            "severity": self.severity.name,
            "location": self.location,
            "message": self.message,
            "old": self.old,
            "new": self.new,
        }


@dataclass
class _Walker:
    changes: list[Change] = field(default_factory=list)

    def emit(self, rule_id: str, location: str, message: str, old: Any = None, new: Any = None) -> None:
        rule(rule_id)  # fail fast on an unknown id
        self.changes.append(Change(rule_id, location, message, old, new))

    # ---- paths and operations ---------------------------------------------------

    def diff_paths(self, old_paths: dict[str, Any], new_paths: dict[str, Any]) -> None:
        for path in _removed(old_paths, new_paths):
            self.emit("path-removed", path, f"Path {path} was removed")
        for path in _added(old_paths, new_paths):
            self.emit("path-added", path, f"Path {path} was added")
        for path in _common(old_paths, new_paths):
            self.diff_path_item(path, old_paths[path] or {}, new_paths[path] or {})

    def diff_path_item(self, path: str, old_item: dict[str, Any], new_item: dict[str, Any]) -> None:
        old_ops = {m: old_item[m] for m in HTTP_METHODS if m in old_item}
        new_ops = {m: new_item[m] for m in HTTP_METHODS if m in new_item}
        for method in _removed(old_ops, new_ops):
            self.emit("operation-removed", _op_loc(method, path), f"Operation {method.upper()} {path} was removed")
        for method in _added(old_ops, new_ops):
            self.emit("operation-added", _op_loc(method, path), f"Operation {method.upper()} {path} was added")
        old_shared = _index_params(old_item.get("parameters", []))
        new_shared = _index_params(new_item.get("parameters", []))
        for method in _common(old_ops, new_ops):
            self.diff_operation(
                _op_loc(method, path),
                old_ops[method] or {},
                new_ops[method] or {},
                old_shared,
                new_shared,
            )

    def diff_operation(
        self,
        loc: str,
        old_op: dict[str, Any],
        new_op: dict[str, Any],
        old_shared: dict[str, Any],
        new_shared: dict[str, Any],
    ) -> None:
        self._diff_deprecated(loc, old_op, new_op)
        for key in ("summary", "description"):
            if old_op.get(key) != new_op.get(key):
                self.emit("description-changed", loc, f"Operation {key} changed", old_op.get(key), new_op.get(key))

        old_params = {**old_shared, **_index_params(old_op.get("parameters", []))}
        new_params = {**new_shared, **_index_params(new_op.get("parameters", []))}
        self.diff_parameters(loc, old_params, new_params)
        self.diff_request_body(loc, old_op.get("requestBody"), new_op.get("requestBody"))
        self.diff_responses(loc, old_op.get("responses", {}) or {}, new_op.get("responses", {}) or {})

    # ---- parameters -------------------------------------------------------------

    def diff_parameters(self, loc: str, old_params: dict[str, Any], new_params: dict[str, Any]) -> None:
        for key in _removed(old_params, new_params):
            self.emit("parameter-removed", f"{loc} > parameters > {key}", f"Parameter {key} was removed")
        for key in _added(old_params, new_params):
            if new_params[key].get("required", False):
                self.emit(
                    "parameter-required-added",
                    f"{loc} > parameters > {key}",
                    f"Required parameter {key} was added",
                )
            else:
                self.emit(
                    "parameter-added-optional",
                    f"{loc} > parameters > {key}",
                    f"Optional parameter {key} was added",
                )
        for key in _common(old_params, new_params):
            self.diff_parameter(f"{loc} > parameters > {key}", old_params[key], new_params[key])

    def diff_parameter(self, loc: str, old_p: dict[str, Any], new_p: dict[str, Any]) -> None:
        old_req = bool(old_p.get("required", False))
        new_req = bool(new_p.get("required", False))
        if not old_req and new_req:
            self.emit("parameter-required-added", loc, "Parameter became required", False, True)
        elif old_req and not new_req:
            self.emit("parameter-required-removed", loc, "Parameter became optional", True, False)

        old_schema = old_p.get("schema", {}) or {}
        new_schema = new_p.get("schema", {}) or {}
        old_type, new_type = _type_of(old_schema), _type_of(new_schema)
        if old_type != new_type:
            self.emit("parameter-type-changed", loc, f"Parameter type changed from {old_type} to {new_type}", old_type, new_type)
        old_enum, new_enum = _enum_of(old_schema), _enum_of(new_schema)
        if old_enum is not None and new_enum is not None:
            for value in _list_removed(old_enum, new_enum):
                self.emit("parameter-enum-value-removed", loc, f"Enum value {value!r} was removed", value, None)
            for value in _list_added(old_enum, new_enum):
                self.emit("parameter-enum-value-added", loc, f"Enum value {value!r} was added", None, value)

        self._diff_deprecated(loc, old_p, new_p)
        if old_p.get("description") != new_p.get("description"):
            rule_id = "required-description-changed" if new_req else "description-changed"
            self.emit(rule_id, loc, "Parameter description changed", old_p.get("description"), new_p.get("description"))

    # ---- request body -----------------------------------------------------------

    def diff_request_body(self, loc: str, old_body: dict[str, Any] | None, new_body: dict[str, Any] | None) -> None:
        body_loc = f"{loc} > request"
        if old_body is None and new_body is None:
            return
        if old_body is None:
            if new_body.get("required", False):
                self.emit("request-body-required-added", body_loc, "A required request body was added", None, True)
            for media in sorted((new_body.get("content") or {}).keys()):
                self.emit("request-content-type-added", f"{body_loc} > {media}", f"Request content type {media} was added")
            return
        if new_body is None:
            for media in sorted((old_body.get("content") or {}).keys()):
                self.emit("request-content-type-removed", f"{body_loc} > {media}", f"Request content type {media} was removed")
            return

        old_req, new_req = bool(old_body.get("required", False)), bool(new_body.get("required", False))
        if not old_req and new_req:
            self.emit("request-body-required-added", body_loc, "Request body became required", False, True)
        elif old_req and not new_req:
            self.emit("request-body-required-removed", body_loc, "Request body became optional", True, False)
        self.diff_content(body_loc, old_body.get("content") or {}, new_body.get("content") or {}, REQUEST)

    # ---- responses --------------------------------------------------------------

    def diff_responses(self, loc: str, old_resp: dict[str, Any], new_resp: dict[str, Any]) -> None:
        old_resp = {str(k): v for k, v in old_resp.items()}
        new_resp = {str(k): v for k, v in new_resp.items()}
        for status in _removed(old_resp, new_resp):
            self.emit("response-status-removed", f"{loc} > response {status}", f"Response {status} was removed")
        for status in _added(old_resp, new_resp):
            self.emit("response-status-added", f"{loc} > response {status}", f"Response {status} was added")
        for status in _common(old_resp, new_resp):
            resp_loc = f"{loc} > response {status}"
            old_r, new_r = old_resp[status] or {}, new_resp[status] or {}
            if old_r.get("description") != new_r.get("description"):
                self.emit("description-changed", resp_loc, "Response description changed", old_r.get("description"), new_r.get("description"))
            self.diff_content(resp_loc, old_r.get("content") or {}, new_r.get("content") or {}, RESPONSE)

    def diff_content(self, loc: str, old_content: dict[str, Any], new_content: dict[str, Any], direction: str) -> None:
        removed_rule = "request-content-type-removed" if direction == REQUEST else "response-content-type-removed"
        added_rule = "request-content-type-added" if direction == REQUEST else "response-content-type-added"
        for media in _removed(old_content, new_content):
            self.emit(removed_rule, f"{loc} > {media}", f"Content type {media} was removed")
        for media in _added(old_content, new_content):
            self.emit(added_rule, f"{loc} > {media}", f"Content type {media} was added")
        for media in _common(old_content, new_content):
            old_schema = (old_content[media] or {}).get("schema") or {}
            new_schema = (new_content[media] or {}).get("schema") or {}
            self.diff_schema(f"{loc} > {media} > body", old_schema, new_schema, direction, required=True)

    # ---- schemas ----------------------------------------------------------------

    def diff_schema(
        self,
        loc: str,
        old_s: dict[str, Any],
        new_s: dict[str, Any],
        direction: str,
        required: bool,
    ) -> None:
        if "$ref" in old_s or "$ref" in new_s:
            return  # unresolved cycle marker left by the loader; nothing more to compare

        old_type, new_type = _type_of(old_s), _type_of(new_s)
        if old_type != new_type:
            self.emit("property-type-changed", loc, f"Type changed from {old_type} to {new_type}", old_type, new_type)
        if old_s.get("format") != new_s.get("format"):
            self.emit("format-changed", loc, "Format changed", old_s.get("format"), new_s.get("format"))

        old_enum, new_enum = _enum_of(old_s), _enum_of(new_s)
        if old_enum is not None and new_enum is not None:
            for value in _list_removed(old_enum, new_enum):
                self.emit("enum-value-removed", loc, f"Enum value {value!r} was removed", value, None)
            for value in _list_added(old_enum, new_enum):
                self.emit("enum-value-added", loc, f"Enum value {value!r} was added", None, value)

        self._diff_deprecated(loc, old_s, new_s)
        if old_s.get("description") != new_s.get("description"):
            rule_id = "required-description-changed" if required else "description-changed"
            self.emit(rule_id, loc, "Description changed", old_s.get("description"), new_s.get("description"))

        self._diff_properties(loc, old_s, new_s, direction)

        old_items, new_items = old_s.get("items"), new_s.get("items")
        if isinstance(old_items, dict) and isinstance(new_items, dict):
            self.diff_schema(f"{loc}[]", old_items, new_items, direction, required)

        for combinator in ("allOf", "oneOf", "anyOf"):
            old_list, new_list = old_s.get(combinator), new_s.get(combinator)
            if isinstance(old_list, list) and isinstance(new_list, list) and len(old_list) == len(new_list):
                for index, (a, b) in enumerate(zip(old_list, new_list)):
                    if isinstance(a, dict) and isinstance(b, dict):
                        self.diff_schema(f"{loc}.{combinator}[{index}]", a, b, direction, required)

    def _diff_properties(self, loc: str, old_s: dict[str, Any], new_s: dict[str, Any], direction: str) -> None:
        old_props = old_s.get("properties") or {}
        new_props = new_s.get("properties") or {}
        old_req = set(old_s.get("required") or [])
        new_req = set(new_s.get("required") or [])

        for name in _removed(old_props, new_props):
            prop_loc = f"{loc}.{name}"
            if direction == RESPONSE:
                self.emit("response-property-removed", prop_loc, f"Response property {name!r} was removed")
            elif name in old_req:
                self.emit("request-required-property-removed", prop_loc, f"Required request property {name!r} was removed")
            else:
                self.emit("request-optional-property-removed", prop_loc, f"Optional request property {name!r} was removed")

        for name in _added(old_props, new_props):
            prop_loc = f"{loc}.{name}"
            if direction == RESPONSE:
                self.emit("response-property-added", prop_loc, f"Response property {name!r} was added")
            elif name in new_req:
                self.emit("request-property-added-required", prop_loc, f"Required request property {name!r} was added")
            else:
                self.emit("request-property-added", prop_loc, f"Optional request property {name!r} was added")

        for name in _common(old_props, new_props):
            prop_loc = f"{loc}.{name}"
            was_req, is_req = name in old_req, name in new_req
            if was_req != is_req:
                if direction == REQUEST:
                    rule_id = "request-property-required-added" if is_req else "request-property-required-removed"
                else:
                    rule_id = "response-property-required-added" if is_req else "response-property-required-removed"
                verb = "became required" if is_req else "became optional"
                self.emit(rule_id, prop_loc, f"Property {name!r} {verb}", was_req, is_req)
            self.diff_schema(prop_loc, old_props[name] or {}, new_props[name] or {}, direction, is_req)

    # ---- shared helpers ---------------------------------------------------------

    def _diff_deprecated(self, loc: str, old_node: dict[str, Any], new_node: dict[str, Any]) -> None:
        old_d, new_d = bool(old_node.get("deprecated", False)), bool(new_node.get("deprecated", False))
        if not old_d and new_d:
            self.emit("deprecated-added", loc, "Marked deprecated", False, True)
        elif old_d and not new_d:
            self.emit("deprecated-removed", loc, "Deprecated flag removed", True, False)


def diff_specs(old_spec: dict[str, Any], new_spec: dict[str, Any]) -> list[Change]:
    """Diff two dereferenced OpenAPI 3.x documents and return every change found."""
    walker = _Walker()
    walker.diff_paths(old_spec.get("paths") or {}, new_spec.get("paths") or {})
    return walker.changes


def worst_severity(changes: Iterable[Change]) -> Severity | None:
    severities = [c.severity for c in changes]
    return max(severities) if severities else None


# ---- module helpers ---------------------------------------------------------------


def _op_loc(method: str, path: str) -> str:
    return f"{method.upper()} {path}"


def _index_params(params: Iterable[dict[str, Any]] | None) -> dict[str, dict[str, Any]]:
    """Key parameters by ``in:name`` so a header and a query param with one name stay distinct."""
    indexed: dict[str, dict[str, Any]] = {}
    for param in params or []:
        if isinstance(param, dict) and "name" in param:
            indexed[f"{param.get('in', '?')}:{param['name']}"] = param
    return indexed


def _type_of(schema: dict[str, Any]) -> str:
    """Normalise ``type`` (string, list in 3.1, or absent) to a stable string."""
    declared = schema.get("type")
    if declared is None:
        if "properties" in schema:
            return "object"
        if "items" in schema:
            return "array"
        return "any"
    if isinstance(declared, list):
        return "|".join(sorted(str(t) for t in declared))
    return str(declared)


def _enum_of(schema: dict[str, Any]) -> list[Any] | None:
    enum = schema.get("enum")
    return list(enum) if isinstance(enum, list) else None


def _removed(old: dict[str, Any], new: dict[str, Any]) -> list[str]:
    return sorted(k for k in old if k not in new)


def _added(old: dict[str, Any], new: dict[str, Any]) -> list[str]:
    return sorted(k for k in new if k not in old)


def _common(old: dict[str, Any], new: dict[str, Any]) -> list[str]:
    return sorted(k for k in old if k in new)


def _list_removed(old: list[Any], new: list[Any]) -> list[Any]:
    return [v for v in old if v not in new]


def _list_added(old: list[Any], new: list[Any]) -> list[Any]:
    return [v for v in new if v not in old]
