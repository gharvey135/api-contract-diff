"""Render a list of changes as plain text, JSON, or Markdown.

All three renderers group by severity (BREAKING first) and keep the differ's traversal
order inside each group so output is stable across runs.
"""

from __future__ import annotations

import json
from typing import Any, Iterable

from api_contract_diff.differ import Change
from api_contract_diff.rules import Severity

SEVERITY_ORDER = (Severity.BREAKING, Severity.WARNING, Severity.INFO)
FORMATS = ("text", "json", "markdown")


def summarize(changes: Iterable[Change]) -> dict[str, int]:
    counts = {sev.name: 0 for sev in SEVERITY_ORDER}
    for change in changes:
        counts[change.severity.name] += 1
    return counts


def group_by_severity(changes: Iterable[Change]) -> dict[Severity, list[Change]]:
    groups: dict[Severity, list[Change]] = {sev: [] for sev in SEVERITY_ORDER}
    for change in changes:
        groups[change.severity].append(change)
    return groups


def render(changes: list[Change], fmt: str, old_name: str = "old", new_name: str = "new") -> str:
    if fmt == "text":
        return render_text(changes, old_name, new_name)
    if fmt == "json":
        return render_json(changes, old_name, new_name)
    if fmt == "markdown":
        return render_markdown(changes, old_name, new_name)
    raise ValueError(f"unknown format {fmt!r}; expected one of {', '.join(FORMATS)}")


def render_text(changes: list[Change], old_name: str = "old", new_name: str = "new") -> str:
    counts = summarize(changes)
    lines = [
        f"api-contract-diff: {old_name} -> {new_name}",
        f"{counts['BREAKING']} breaking, {counts['WARNING']} warning, {counts['INFO']} info",
    ]
    if not changes:
        lines.append("No changes detected.")
        return "\n".join(lines) + "\n"
    for severity, group in group_by_severity(changes).items():
        if not group:
            continue
        lines.append("")
        lines.append(f"{severity.name} ({len(group)})")
        for change in group:
            lines.append(f"  [{change.rule_id}] {change.location}")
            lines.append(f"      {change.message}{_detail(change)}")
    return "\n".join(lines) + "\n"


def render_json(changes: list[Change], old_name: str = "old", new_name: str = "new") -> str:
    payload: dict[str, Any] = {
        "old": old_name,
        "new": new_name,
        "summary": summarize(changes),
        "changes": [c.to_dict() for c in _ordered(changes)],
    }
    return json.dumps(payload, indent=2, default=str) + "\n"


def render_markdown(changes: list[Change], old_name: str = "old", new_name: str = "new") -> str:
    counts = summarize(changes)
    lines = [
        "# API contract diff",
        "",
        f"`{old_name}` -> `{new_name}`",
        "",
        "| Severity | Count |",
        "| --- | ---: |",
        f"| BREAKING | {counts['BREAKING']} |",
        f"| WARNING | {counts['WARNING']} |",
        f"| INFO | {counts['INFO']} |",
    ]
    if not changes:
        lines += ["", "No changes detected."]
        return "\n".join(lines) + "\n"
    for severity, group in group_by_severity(changes).items():
        if not group:
            continue
        lines += [
            "",
            f"## {severity.name} ({len(group)})",
            "",
            "| Rule | Location | Change |",
            "| --- | --- | --- |",
        ]
        for change in group:
            lines.append(
                f"| `{change.rule_id}` | `{_md_escape(change.location)}` | {_md_escape(change.message + _detail(change))} |"
            )
    return "\n".join(lines) + "\n"


def _ordered(changes: Iterable[Change]) -> list[Change]:
    return [c for group in group_by_severity(changes).values() for c in group]


def _detail(change: Change) -> str:
    """Append ``old -> new`` for changes where both sides carry a scalar value."""
    if change.old is None and change.new is None:
        return ""
    if isinstance(change.old, (dict, list)) or isinstance(change.new, (dict, list)):
        return ""
    if change.old is None or change.new is None:
        return ""
    if isinstance(change.old, bool) and isinstance(change.new, bool):
        return ""  # the message already says "became required" or "marked deprecated"
    return f" ({_short(change.old)} -> {_short(change.new)})"


def _short(value: Any, limit: int = 60) -> str:
    if isinstance(value, str):
        text = json.dumps(value) if (" " in value or not value) else value
    else:
        text = str(value)
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _md_escape(text: str) -> str:
    return text.replace("|", "\\|")
