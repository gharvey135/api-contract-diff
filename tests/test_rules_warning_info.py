"""WARNING and INFO rules, plus the no-change baseline."""

from api_contract_diff.rules import RULES, Severity

from helpers import json_response, mutate, obj, operation, rule_ids, run_diff, spec

BASE = spec(
    {
        "/pets": {
            "get": operation(
                summary="List pets",
                parameters=[
                    {"name": "limit", "in": "query", "description": "Page size", "schema": {"type": "integer"}},
                    {"name": "id", "in": "path", "required": True, "description": "Pet id", "schema": {"type": "string"}},
                ],
                responses={
                    "200": json_response(
                        obj(
                            {
                                "id": {"type": "string", "description": "Identifier"},
                                "kind": {"type": "string", "enum": ["dog", "cat"]},
                                "nickname": {"type": "string", "description": "Optional name"},
                            },
                            ["id"],
                        )
                    )
                },
            ),
            "post": operation(request_schema=obj({"name": {"type": "string"}}, ["name"])),
        }
    }
)


def response_schema(d):
    return d["paths"]["/pets"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]


def test_identical_specs_produce_no_changes():
    assert run_diff(BASE, mutate(BASE, lambda d: None)) == []


def test_new_optional_response_field_is_warning():
    new = mutate(BASE, lambda d: response_schema(d)["properties"].update(color={"type": "string"}))
    changes = run_diff(BASE, new)
    assert rule_ids(changes) == ["response-property-added"]
    assert changes[0].severity == Severity.WARNING


def test_new_optional_request_field_is_info():
    def edit(d):
        d["paths"]["/pets"]["post"]["requestBody"]["content"]["application/json"]["schema"]["properties"]["tag"] = {"type": "string"}

    changes = run_diff(BASE, mutate(BASE, edit))
    assert rule_ids(changes) == ["request-property-added"]
    assert changes[0].severity == Severity.INFO


def test_deprecated_flag_added_on_operation():
    new = mutate(BASE, lambda d: d["paths"]["/pets"]["get"].update(deprecated=True))
    changes = run_diff(BASE, new)
    assert rule_ids(changes) == ["deprecated-added"]
    assert changes[0].severity == Severity.WARNING


def test_description_change_on_required_parameter_is_warning():
    new = mutate(BASE, lambda d: d["paths"]["/pets"]["get"]["parameters"][1].update(description="Pet identifier"))
    changes = run_diff(BASE, new)
    assert rule_ids(changes) == ["required-description-changed"]
    assert changes[0].severity == Severity.WARNING


def test_description_change_on_optional_parameter_is_info():
    new = mutate(BASE, lambda d: d["paths"]["/pets"]["get"]["parameters"][0].update(description="Max items"))
    changes = run_diff(BASE, new)
    assert rule_ids(changes) == ["description-changed"]
    assert changes[0].severity == Severity.INFO


def test_description_change_on_required_property_is_warning_and_optional_is_info():
    def edit(d):
        response_schema(d)["properties"]["id"]["description"] = "Unique identifier"
        response_schema(d)["properties"]["nickname"]["description"] = "Display name"

    changes = run_diff(BASE, mutate(BASE, edit))
    assert sorted(rule_ids(changes)) == ["description-changed", "required-description-changed"]


def test_enum_value_added_is_warning():
    new = mutate(BASE, lambda d: response_schema(d)["properties"]["kind"]["enum"].append("bird"))
    changes = run_diff(BASE, new)
    assert rule_ids(changes) == ["enum-value-added"]
    assert changes[0].severity == Severity.WARNING
    assert changes[0].new == "bird"


def test_new_path_operation_and_optional_param_are_info():
    def edit(d):
        d["paths"]["/owners"] = {"get": operation()}
        d["paths"]["/pets"]["put"] = operation()
        d["paths"]["/pets"]["get"]["parameters"].append({"name": "sort", "in": "query", "schema": {"type": "string"}})

    changes = run_diff(BASE, mutate(BASE, edit))
    assert sorted(rule_ids(changes)) == ["operation-added", "parameter-added-optional", "path-added"]
    assert all(c.severity == Severity.INFO for c in changes)


def test_operation_summary_change_is_info():
    new = mutate(BASE, lambda d: d["paths"]["/pets"]["get"].update(summary="List all pets"))
    changes = run_diff(BASE, new)
    assert rule_ids(changes) == ["description-changed"]
    assert (changes[0].old, changes[0].new) == ("List pets", "List all pets")


def test_format_change_is_warning():
    new = mutate(BASE, lambda d: response_schema(d)["properties"]["id"].update(format="uuid"))
    changes = run_diff(BASE, new)
    assert rule_ids(changes) == ["format-changed"]
    assert changes[0].severity == Severity.WARNING


def test_unknown_rule_id_fails_loudly():
    import pytest

    from api_contract_diff.differ import _Walker

    with pytest.raises(KeyError):
        _Walker().emit("no-such-rule", "/x", "boom")


def test_every_rule_has_a_reason_for_the_readme_table():
    for rule in RULES.values():
        assert rule.title and rule.why, rule.id
        assert isinstance(rule.severity, Severity)
