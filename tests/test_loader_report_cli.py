"""Loader (formats, $ref, cycles, errors), report renderers, and CLI exit codes."""

import json

import pytest

from api_contract_diff.cli import EXIT_ERROR, EXIT_FAIL, EXIT_OK, main
from api_contract_diff.differ import Change, diff_specs
from api_contract_diff.loader import LoaderError, load_spec, prepare_spec, resolve_refs
from api_contract_diff.report import render, render_json, render_markdown, render_text, summarize

from helpers import FIXTURES

V1 = FIXTURES / "pets-v1.yaml"
V2_BREAKING = FIXTURES / "pets-v2-breaking.json"
V2_WARNING = FIXTURES / "pets-v2-warning.yaml"


# ---- loader -----------------------------------------------------------------------


def test_loads_yaml_and_json_and_inlines_component_refs():
    yaml_spec = load_spec(V1)
    json_spec = load_spec(V2_BREAKING)
    schema = yaml_spec["paths"]["/pets"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
    assert schema["properties"]["id"] == {"type": "string"}
    assert json_spec["paths"]["/pets"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["type"] == "object"


def test_cyclic_refs_are_cut_instead_of_recursing_forever():
    spec = load_spec(V1)
    pet = spec["components"]["schemas"]["Pet"]
    nested_pet = pet["properties"]["owner"]["properties"]["pets"]["items"]
    assert nested_pet["properties"]["id"] == {"type": "string"}
    assert nested_pet["properties"]["owner"] == {"$ref": "#/components/schemas/Owner"}
    # and the differ treats the cycle marker as opaque rather than crashing
    assert diff_specs(spec, spec) == []


def test_ref_siblings_are_merged_over_target():
    doc = {
        "openapi": "3.1.0",
        "paths": {},
        "components": {"schemas": {"A": {"type": "string", "description": "base"}}},
        "x": {"$ref": "#/components/schemas/A", "description": "override"},
    }
    assert resolve_refs(doc)["x"] == {"type": "string", "description": "override"}


def test_rejects_openapi_2():
    with pytest.raises(LoaderError, match="OpenAPI 3.x"):
        load_spec(FIXTURES / "swagger2.yaml")


def test_rejects_remote_ref():
    with pytest.raises(LoaderError, match="remote or file"):
        load_spec(FIXTURES / "remote-ref.yaml")


def test_rejects_unresolvable_local_ref():
    doc = {"openapi": "3.0.0", "paths": {"/x": {"$ref": "#/components/pathItems/missing"}}}
    with pytest.raises(LoaderError, match="unresolvable"):
        prepare_spec(doc)


def test_missing_file_and_bad_syntax(tmp_path):
    with pytest.raises(LoaderError, match="not found"):
        load_spec(tmp_path / "nope.yaml")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    with pytest.raises(LoaderError, match="could not parse"):
        load_spec(bad)


# ---- report -----------------------------------------------------------------------


@pytest.fixture
def sample_changes():
    return [
        Change("path-added", "/new", "Path /new was added"),
        Change("path-removed", "/old", "Path /old was removed"),
        Change("enum-value-added", "GET /x > response 200 > application/json > body.kind", "Enum value 'a' was added", None, "a"),
        Change("property-type-changed", "GET /x > response 200 > application/json > body.id", "Type changed", "string", "integer"),
    ]


def test_summary_counts(sample_changes):
    assert summarize(sample_changes) == {"BREAKING": 2, "WARNING": 1, "INFO": 1}


def test_text_report_groups_breaking_first(sample_changes):
    text = render_text(sample_changes, "a.yaml", "b.yaml")
    assert text.startswith("api-contract-diff: a.yaml -> b.yaml\n2 breaking, 1 warning, 1 info\n")
    assert text.index("BREAKING (2)") < text.index("WARNING (1)") < text.index("INFO (1)")
    assert "(string -> integer)" in text


def test_json_report_is_machine_readable(sample_changes):
    payload = json.loads(render_json(sample_changes))
    assert payload["summary"] == {"BREAKING": 2, "WARNING": 1, "INFO": 1}
    assert payload["changes"][0]["severity"] == "BREAKING"
    assert payload["changes"][-1] == {
        "rule": "path-added",
        "severity": "INFO",
        "location": "/new",
        "message": "Path /new was added",
        "old": None,
        "new": None,
    }


def test_markdown_report_has_tables_and_escapes_pipes():
    changes = [Change("path-removed", "/a|b", "Path /a|b was removed")]
    md = render_markdown(changes)
    assert "| BREAKING | 1 |" in md
    assert "## BREAKING (1)" in md
    assert "`/a\\|b`" in md


def test_empty_report_says_so():
    assert "No changes detected." in render_text([])
    assert "No changes detected." in render_markdown([])
    assert json.loads(render_json([]))["changes"] == []


def test_unknown_format_raises():
    with pytest.raises(ValueError):
        render([], "xml")


# ---- cli --------------------------------------------------------------------------


def test_cli_exits_1_on_breaking_change(capsys):
    code = main([str(V1), str(V2_BREAKING)])
    out = capsys.readouterr().out
    assert code == EXIT_FAIL
    assert "[path-removed] /pets/{petId}" in out


def test_cli_exits_0_when_only_warnings_by_default(capsys):
    assert main([str(V1), str(V2_WARNING)]) == EXIT_OK
    assert "deprecated-added" in capsys.readouterr().out


def test_cli_fail_on_warning_promotes_exit_code():
    assert main([str(V1), str(V2_WARNING), "--fail-on", "warning"]) == EXIT_FAIL


def test_cli_fail_on_none_never_fails():
    assert main([str(V1), str(V2_BREAKING), "--fail-on", "none"]) == EXIT_OK


def test_cli_identical_specs_exit_0(capsys):
    assert main([str(V1), str(V1)]) == EXIT_OK
    assert "No changes detected." in capsys.readouterr().out


def test_cli_json_and_markdown_formats(capsys):
    main([str(V1), str(V2_BREAKING), "--format", "json"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["summary"]["BREAKING"] >= 1
    main([str(V1), str(V2_BREAKING), "--format", "markdown"])
    assert capsys.readouterr().out.startswith("# API contract diff")


def test_cli_exits_2_on_loader_error(capsys):
    assert main([str(V1), str(FIXTURES / "swagger2.yaml")]) == EXIT_ERROR
    assert "error:" in capsys.readouterr().err


def test_examples_match_checked_in_report(capsys, monkeypatch):
    repo = FIXTURES.parents[1]
    monkeypatch.chdir(repo)
    main(["examples/customers-v1.yaml", "examples/customers-v2.yaml", "--format", "markdown"])
    assert capsys.readouterr().out == (repo / "examples" / "expected-report.md").read_text()
