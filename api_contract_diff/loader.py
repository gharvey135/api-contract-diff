"""Load an OpenAPI 3.x document from JSON or YAML and inline local ``$ref`` pointers.

Only local references (``#/components/...`` and other in-document JSON pointers) are
supported. Remote and file references raise ``LoaderError`` so the caller sees a clear
message instead of a silent mis-diff.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml


class LoaderError(Exception):
    """Raised when a spec cannot be read, parsed, or dereferenced."""


def load_spec(path: str | Path) -> dict[str, Any]:
    """Read ``path`` (JSON or YAML), validate it is OpenAPI 3.x, and resolve local refs."""
    path = Path(path)
    if not path.exists():
        raise LoaderError(f"spec not found: {path}")
    text = path.read_text(encoding="utf-8")
    raw = parse_text(text, path.suffix)
    return prepare_spec(raw, source=str(path))


def parse_text(text: str, suffix: str = "") -> Any:
    """Parse JSON or YAML. JSON is tried first for ``.json`` files, YAML otherwise."""
    suffix = suffix.lower()
    try:
        if suffix == ".json":
            return json.loads(text)
        return yaml.safe_load(text)
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        raise LoaderError(f"could not parse spec: {exc}") from exc


def prepare_spec(raw: Any, source: str = "<memory>") -> dict[str, Any]:
    """Validate the document shape and return a copy with all local refs inlined."""
    if not isinstance(raw, dict):
        raise LoaderError(f"{source}: top level must be a mapping")
    version = str(raw.get("openapi", ""))
    if not version.startswith("3."):
        found = version or "missing"
        raise LoaderError(
            f"{source}: only OpenAPI 3.x is supported (found openapi: {found}). "
            "OpenAPI 2.0 (Swagger) documents must be converted first."
        )
    if not isinstance(raw.get("paths", {}), dict):
        raise LoaderError(f"{source}: 'paths' must be a mapping")
    return resolve_refs(raw)


def resolve_refs(doc: dict[str, Any]) -> dict[str, Any]:
    """Return a deep copy of ``doc`` with every local ``$ref`` replaced by its target.

    Cycles are broken by leaving the inner ``$ref`` in place once a pointer is already
    on the resolution stack. Sibling keys next to a ``$ref`` are merged over the target,
    which matches OpenAPI 3.1 semantics and is harmless for 3.0.
    """

    def resolve(node: Any, stack: tuple[str, ...]) -> Any:
        if isinstance(node, list):
            return [resolve(item, stack) for item in node]
        if not isinstance(node, dict):
            return node
        ref = node.get("$ref")
        if isinstance(ref, str):
            if not ref.startswith("#"):
                raise LoaderError(
                    f"remote or file $ref is not supported: {ref!r} "
                    "(bundle the document into a single file first)"
                )
            if ref in stack:
                return {"$ref": ref}
            target = _lookup_pointer(doc, ref)
            resolved = resolve(target, stack + (ref,))
            siblings = {k: v for k, v in node.items() if k != "$ref"}
            if siblings and isinstance(resolved, dict):
                merged = dict(resolved)
                merged.update(resolve(siblings, stack))
                return merged
            return resolved
        return {key: resolve(value, stack) for key, value in node.items()}

    return resolve(doc, ())


def _lookup_pointer(doc: dict[str, Any], ref: str) -> Any:
    """Resolve a JSON pointer such as ``#/components/schemas/Customer``."""
    pointer = ref[1:]
    if pointer.startswith("/"):
        pointer = pointer[1:]
    node: Any = doc
    if not pointer:
        return node
    for raw_token in pointer.split("/"):
        token = raw_token.replace("~1", "/").replace("~0", "~")
        if isinstance(node, dict) and token in node:
            node = node[token]
        elif isinstance(node, list) and token.isdigit() and int(token) < len(node):
            node = node[int(token)]
        else:
            raise LoaderError(f"unresolvable $ref: {ref!r}")
    return node
