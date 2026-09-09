"""One small spec pair per BREAKING rule."""

from api_contract_diff.rules import Severity

from helpers import json_response, mutate, obj, operation, rule_ids, run_diff, spec

BASE = spec(
    {
        "/pets": {
            "get": operation(
                parameters=[{"name": "limit", "in": "query", "schema": {"type": "integer"}}],
                responses={
                    "200": json_response(
                        obj({"id": {"type": "string"}, "kind": {"type": "string", "enum": ["dog", "cat"]}}, ["id"])
                    ),
                    "404": {"description": "missing"},
                },
            ),
            "post": operation(
                request_schema=obj({"name": {"type": "string"}, "tag": {"type": "string"}}, ["name"]),
                responses={"201": json_response(obj({"id": {"type": "string"}}, ["id"]))},
            ),
        },
        "/owners": {"get": operation()},
    }
)


def only_breaking(changes):
    return [c for c in changes if c.severity == Severity.BREAKING]


def test_removed_path():
    new = mutate(BASE, lambda d: d["paths"].pop("/owners"))
    changes = run_diff(BASE, new)
    assert rule_ids(changes) == ["path-removed"]
    assert changes[0].location == "/owners"


def test_removed_operation():
    new = mutate(BASE, lambda d: d["paths"]["/pets"].pop("post"))
    assert rule_ids(run_diff(BASE, new)) == ["operation-removed"]


def test_removed_parameter():
    new = mutate(BASE, lambda d: d["paths"]["/pets"]["get"]["parameters"].clear())
    changes = run_diff(BASE, new)
    assert rule_ids(changes) == ["parameter-removed"]
    assert changes[0].location == "GET /pets > parameters > query:limit"


def test_new_required_parameter():
    new = mutate(
        BASE,
        lambda d: d["paths"]["/pets"]["get"]["parameters"].append(
            {"name": "X-Tenant", "in": "header", "required": True, "schema": {"type": "string"}}
        ),
    )
    assert rule_ids(run_diff(BASE, new)) == ["parameter-required-added"]


def test_existing_parameter_made_required():
    new = mutate(BASE, lambda d: d["paths"]["/pets"]["get"]["parameters"][0].update(required=True))
    assert rule_ids(run_diff(BASE, new)) == ["parameter-required-added"]


def test_parameter_type_change():
    new = mutate(BASE, lambda d: d["paths"]["/pets"]["get"]["parameters"][0]["schema"].update(type="string"))
    changes = run_diff(BASE, new)
    assert rule_ids(changes) == ["parameter-type-changed"]
    assert (changes[0].old, changes[0].new) == ("integer", "string")


def test_removed_required_request_field():
    def edit(d):
        schema = d["paths"]["/pets"]["post"]["requestBody"]["content"]["application/json"]["schema"]
        schema["properties"].pop("name")
        schema["required"] = []

    changes = run_diff(BASE, mutate(BASE, edit))
    assert rule_ids(changes) == ["request-required-property-removed"]


def test_new_required_request_field_is_breaking_but_optional_is_info():
    def edit(d):
        schema = d["paths"]["/pets"]["post"]["requestBody"]["content"]["application/json"]["schema"]
        schema["properties"]["owner_id"] = {"type": "string"}
        schema["properties"]["note"] = {"type": "string"}
        schema["required"].append("owner_id")

    changes = run_diff(BASE, mutate(BASE, edit))
    by_rule = {c.rule_id: c for c in changes}
    assert by_rule["request-property-added-required"].severity == Severity.BREAKING
    assert by_rule["request-property-added"].severity == Severity.INFO


def test_response_status_removed():
    new = mutate(BASE, lambda d: d["paths"]["/pets"]["get"]["responses"].pop("404"))
    assert rule_ids(run_diff(BASE, new)) == ["response-status-removed"]


def test_response_property_removed():
    def edit(d):
        d["paths"]["/pets"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["properties"].pop("kind")

    changes = run_diff(BASE, mutate(BASE, edit))
    assert rule_ids(changes) == ["response-property-removed"]
    assert changes[0].location == "GET /pets > response 200 > application/json > body.kind"


def test_property_type_changed():
    def edit(d):
        d["paths"]["/pets"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["properties"]["id"]["type"] = "integer"

    changes = run_diff(BASE, mutate(BASE, edit))
    assert rule_ids(changes) == ["property-type-changed"]
    assert changes[0].severity == Severity.BREAKING


def test_enum_value_removed():
    def edit(d):
        d["paths"]["/pets"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["properties"]["kind"]["enum"] = ["dog"]

    changes = run_diff(BASE, mutate(BASE, edit))
    assert rule_ids(changes) == ["enum-value-removed"]
    assert changes[0].old == "cat"


def test_required_added_to_existing_request_property():
    def edit(d):
        d["paths"]["/pets"]["post"]["requestBody"]["content"]["application/json"]["schema"]["required"].append("tag")

    changes = run_diff(BASE, mutate(BASE, edit))
    assert rule_ids(changes) == ["request-property-required-added"]
    assert changes[0].severity == Severity.BREAKING


def test_response_property_no_longer_required():
    def edit(d):
        d["paths"]["/pets"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["required"] = []

    changes = run_diff(BASE, mutate(BASE, edit))
    assert rule_ids(changes) == ["response-property-required-removed"]
    assert changes[0].severity == Severity.BREAKING


def test_request_body_made_required():
    base = spec({"/pets": {"post": operation(request_schema=obj({"a": {"type": "string"}}))}})
    base["paths"]["/pets"]["post"]["requestBody"]["required"] = False
    new = mutate(base, lambda d: d["paths"]["/pets"]["post"]["requestBody"].update(required=True))
    assert rule_ids(run_diff(base, new)) == ["request-body-required-added"]


def test_nested_array_item_change_is_reported_with_array_location():
    base = spec(
        {"/pets": {"get": operation(responses={"200": json_response(obj({"items": {"type": "array", "items": obj({"a": {"type": "string"}})}}))})}}
    )

    def edit(d):
        d["paths"]["/pets"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["properties"]["items"]["items"]["properties"].pop("a")

    changes = run_diff(base, mutate(base, edit))
    assert rule_ids(changes) == ["response-property-removed"]
    assert changes[0].location.endswith("body.items[].a")
