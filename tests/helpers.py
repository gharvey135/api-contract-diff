"""Helpers that build minimal OpenAPI documents in a few lines per test."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

from api_contract_diff.differ import Change, diff_specs
from api_contract_diff.loader import prepare_spec

FIXTURES = Path(__file__).parent / "fixtures"


def spec(paths: dict[str, Any], components: dict[str, Any] | None = None) -> dict[str, Any]:
    doc: dict[str, Any] = {"openapi": "3.0.3", "info": {"title": "t", "version": "1"}, "paths": paths}
    if components:
        doc["components"] = components
    return doc


def operation(
    responses: dict[str, Any] | None = None,
    parameters: list[dict[str, Any]] | None = None,
    request_schema: dict[str, Any] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    op: dict[str, Any] = {"responses": responses or {"200": {"description": "ok"}}}
    if parameters is not None:
        op["parameters"] = parameters
    if request_schema is not None:
        op["requestBody"] = {"required": True, "content": {"application/json": {"schema": request_schema}}}
    op.update(extra)
    return op


def json_response(schema: dict[str, Any], description: str = "ok") -> dict[str, Any]:
    return {"description": description, "content": {"application/json": {"schema": schema}}}


def obj(properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    schema: dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        schema["required"] = required
    return schema


def run_diff(old: dict[str, Any], new: dict[str, Any]) -> list[Change]:
    return diff_specs(prepare_spec(old), prepare_spec(new))


def rule_ids(changes: list[Change]) -> list[str]:
    return [c.rule_id for c in changes]


def mutate(doc: dict[str, Any], apply) -> dict[str, Any]:
    """Deep copy ``doc`` and apply ``apply(copy)`` so old/new pairs share a base."""
    copied = copy.deepcopy(doc)
    apply(copied)
    return copied
