"""Classification rules: one entry per kind of change the differ can emit.

The differ never decides severity on its own. It emits a rule id, and the severity and
the client-facing explanation live here so the policy can be read, reviewed, and changed
in one place.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


class Severity(IntEnum):
    """Ordered so that ``max()`` over a list of changes yields the worst one."""

    INFO = 0
    WARNING = 1
    BREAKING = 2

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.name


@dataclass(frozen=True)
class Rule:
    id: str
    severity: Severity
    title: str
    why: str


_RULES: list[Rule] = [
    # ---- BREAKING ---------------------------------------------------------------
    Rule(
        "path-removed",
        Severity.BREAKING,
        "Path removed",
        "Every client calling the path gets 404.",
    ),
    Rule(
        "operation-removed",
        Severity.BREAKING,
        "Operation removed",
        "Clients using that method on the path get 405 or 404.",
    ),
    Rule(
        "parameter-removed",
        Severity.BREAKING,
        "Parameter removed",
        "Servers typically reject or silently ignore the value; either way client intent is lost.",
    ),
    Rule(
        "parameter-required-added",
        Severity.BREAKING,
        "Required parameter added, or existing parameter made required",
        "Existing requests that omit it now fail validation.",
    ),
    Rule(
        "parameter-type-changed",
        Severity.BREAKING,
        "Parameter type changed",
        "Values that used to validate are now rejected, and typed client SDKs no longer compile.",
    ),
    Rule(
        "parameter-enum-value-removed",
        Severity.BREAKING,
        "Parameter enum value removed",
        "Clients still sending the removed value get a validation error.",
    ),
    Rule(
        "request-body-required-added",
        Severity.BREAKING,
        "Request body made required",
        "Requests that legitimately sent no body now fail.",
    ),
    Rule(
        "request-content-type-removed",
        Severity.BREAKING,
        "Request content type removed",
        "Clients sending that media type get 415.",
    ),
    Rule(
        "request-required-property-removed",
        Severity.BREAKING,
        "Required request property removed",
        "Clients still send it; strict servers reject unknown fields and lenient ones drop data.",
    ),
    Rule(
        "request-property-required-added",
        Severity.BREAKING,
        "Existing request property made required",
        "Payloads that omitted the field now fail validation.",
    ),
    Rule(
        "request-property-added-required",
        Severity.BREAKING,
        "New required request property",
        "No existing client sends it, so every existing request fails validation.",
    ),
    Rule(
        "response-status-removed",
        Severity.BREAKING,
        "Response status removed",
        "Client code branches on status; an undocumented status lands in the error path.",
    ),
    Rule(
        "response-content-type-removed",
        Severity.BREAKING,
        "Response content type removed",
        "Clients negotiating that media type get 406 or an unparseable body.",
    ),
    Rule(
        "response-property-removed",
        Severity.BREAKING,
        "Response property removed",
        "Clients reading the field get null, KeyError, or a deserialization failure.",
    ),
    Rule(
        "response-property-required-removed",
        Severity.BREAKING,
        "Response property no longer guaranteed",
        "Clients that treat the field as always present now hit nulls.",
    ),
    Rule(
        "property-type-changed",
        Severity.BREAKING,
        "Property type changed",
        "Typed deserializers fail and untyped code does the wrong arithmetic or comparison.",
    ),
    Rule(
        "enum-value-removed",
        Severity.BREAKING,
        "Enum value removed",
        "Clients still sending it are rejected; clients switching on it lose a branch.",
    ),
    # ---- WARNING ----------------------------------------------------------------
    Rule(
        "response-property-added",
        Severity.WARNING,
        "New optional response property",
        "Clients with strict deserialization (fail on unknown fields) will break.",
    ),
    Rule(
        "request-optional-property-removed",
        Severity.WARNING,
        "Optional request property removed",
        "Clients still sending it get either a rejection or silent data loss.",
    ),
    Rule(
        "deprecated-added",
        Severity.WARNING,
        "Deprecated flag added",
        "Not breaking today, but it is the announcement of a future removal.",
    ),
    Rule(
        "enum-value-added",
        Severity.WARNING,
        "Enum value added",
        "Clients with exhaustive switch statements or strict enum parsing will fail on the new value.",
    ),
    Rule(
        "parameter-enum-value-added",
        Severity.WARNING,
        "Parameter enum value added",
        "Harmless for senders, but responses filtered by the new value may surprise consumers.",
    ),
    Rule(
        "format-changed",
        Severity.WARNING,
        "Property format changed",
        "Same JSON type, but SDK generators map formats to different native types.",
    ),
    Rule(
        "required-description-changed",
        Severity.WARNING,
        "Description changed on a required element",
        "Wording changes on required inputs often signal a semantic change worth a human look.",
    ),
    # ---- INFO -------------------------------------------------------------------
    Rule("path-added", Severity.INFO, "Path added", "Purely additive."),
    Rule("operation-added", Severity.INFO, "Operation added", "Purely additive."),
    Rule(
        "parameter-added-optional",
        Severity.INFO,
        "Optional parameter added",
        "Existing requests are unaffected.",
    ),
    Rule(
        "parameter-required-removed",
        Severity.INFO,
        "Parameter made optional",
        "Existing requests that send it keep working.",
    ),
    Rule(
        "request-body-required-removed",
        Severity.INFO,
        "Request body made optional",
        "Existing requests keep working.",
    ),
    Rule(
        "request-content-type-added",
        Severity.INFO,
        "Request content type added",
        "Purely additive.",
    ),
    Rule(
        "request-property-added",
        Severity.INFO,
        "New optional request property",
        "Existing payloads remain valid.",
    ),
    Rule(
        "request-property-required-removed",
        Severity.INFO,
        "Request property made optional",
        "Existing payloads remain valid.",
    ),
    Rule("response-status-added", Severity.INFO, "Response status added", "Additive, though clients should handle it."),
    Rule(
        "response-content-type-added",
        Severity.INFO,
        "Response content type added",
        "Purely additive.",
    ),
    Rule(
        "response-property-required-added",
        Severity.INFO,
        "Response property now guaranteed",
        "A stronger promise to clients.",
    ),
    Rule(
        "description-changed",
        Severity.INFO,
        "Description or summary changed",
        "Documentation only.",
    ),
    Rule(
        "deprecated-removed",
        Severity.INFO,
        "Deprecated flag removed",
        "Documentation only.",
    ),
]

RULES: dict[str, Rule] = {rule.id: rule for rule in _RULES}


def rule(rule_id: str) -> Rule:
    """Look up a rule by id. Raises ``KeyError`` for unknown ids so typos fail loudly."""
    return RULES[rule_id]


def rules_by_severity(severity: Severity) -> list[Rule]:
    return [r for r in _RULES if r.severity == severity]
