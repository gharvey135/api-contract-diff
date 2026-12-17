# api-contract-diff

Diffs two OpenAPI 3.x specs (JSON or YAML) and classifies every change as BREAKING, WARNING, or INFO.
Exits non-zero on breaking changes so it can gate a pull request or a release pipeline.

Why: as a TAM for 150+ enterprise API accounts, unannounced breaking changes were the number one source
of customer escalations. Every one of them was visible in the spec diff before it shipped. This is the
check that should have existed on the provider side.

Run it: `python3 -m venv .venv && . .venv/bin/activate && pip install -e . && api-contract-diff examples/customers-v1.yaml examples/customers-v2.yaml`

What it proves: 17 breaking rules, 7 warning rules, 13 info rules, 50 tests, one dependency (PyYAML).
Label: reference implementation, built for this portfolio, not extracted from an employer's codebase.

## Example output

Real output from `api-contract-diff examples/customers-v1.yaml examples/customers-v2.yaml` (exit code 1).
The example pair is a fictional payments platform's Customers API moving from v1 to v2.

```text
api-contract-diff: examples/customers-v1.yaml -> examples/customers-v2.yaml
14 breaking, 15 warning, 5 info

BREAKING (14)
  [parameter-removed] GET /customers > parameters > query:limit
      Parameter query:limit was removed
  [parameter-enum-value-removed] GET /customers > parameters > query:status
      Enum value 'suspended' was removed
  [response-property-removed] GET /customers > response 200 > application/json > body.data[].phone
      Response property 'phone' was removed
  [enum-value-removed] GET /customers > response 200 > application/json > body.data[].status
      Enum value 'suspended' was removed
  [parameter-required-added] POST /customers > parameters > header:Idempotency-Key
      Required parameter header:Idempotency-Key was added
  [request-property-required-added] POST /customers > request > application/json > body.phone
      Property 'phone' became required
  [response-property-removed] POST /customers > response 201 > application/json > body.phone
      Response property 'phone' was removed
  [enum-value-removed] POST /customers > response 201 > application/json > body.status
      Enum value 'suspended' was removed
  [operation-removed] DELETE /customers/{customerId}
      Operation DELETE /customers/{customerId} was removed
  [response-status-removed] GET /customers/{customerId} > response 401
      Response 401 was removed
  [response-property-removed] GET /customers/{customerId} > response 200 > application/json > body.phone
      Response property 'phone' was removed
  [enum-value-removed] GET /customers/{customerId} > response 200 > application/json > body.status
      Enum value 'suspended' was removed
  [response-property-removed] PATCH /customers/{customerId} > response 200 > application/json > body.phone
      Response property 'phone' was removed
  [enum-value-removed] PATCH /customers/{customerId} > response 200 > application/json > body.status
      Enum value 'suspended' was removed

WARNING (15)
  [parameter-enum-value-added] GET /customers > parameters > query:status
      Enum value 'closed' was added
  [response-property-added] GET /customers > response 200 > application/json > body.data[].balance
      Response property 'balance' was added
  [enum-value-added] GET /customers > response 200 > application/json > body.data[].status
      Enum value 'closed' was added
  [response-property-added] POST /customers > response 201 > application/json > body.balance
      Response property 'balance' was added
  [enum-value-added] POST /customers > response 201 > application/json > body.status
      Enum value 'closed' was added
  [response-property-added] GET /customers/{customerId} > response 200 > application/json > body.balance
      Response property 'balance' was added
  [enum-value-added] GET /customers/{customerId} > response 200 > application/json > body.status
      Enum value 'closed' was added
  [response-property-added] PATCH /customers/{customerId} > response 200 > application/json > body.balance
      Response property 'balance' was added
  [enum-value-added] PATCH /customers/{customerId} > response 200 > application/json > body.status
      Enum value 'closed' was added
  [deprecated-added] GET /customers/{customerId}/payment-methods
      Marked deprecated
  [response-property-added] GET /customers/{customerId}/payment-methods > response 200 > application/json > body.data[].brand
      Response property 'brand' was added
  [enum-value-added] GET /customers/{customerId}/payment-methods > response 200 > application/json > body.data[].type
      Enum value 'wallet' was added
  [required-description-changed] POST /customers/{customerId}/payment-methods > request > application/json > body.token
      Description changed ("Single-use token from the Ledgerline.js client library." -> "Single-use token from Ledgerline.js or the mobile SDKs.")
  [response-property-added] POST /customers/{customerId}/payment-methods > response 201 > application/json > body.brand
      Response property 'brand' was added
  [enum-value-added] POST /customers/{customerId}/payment-methods > response 201 > application/json > body.type
      Enum value 'wallet' was added

INFO (5)
  [path-added] /customers/{customerId}/archive
      Path /customers/{customerId}/archive was added
  [description-changed] GET /customers
      Operation summary changed ("List customers" -> "List customers (paginated)")
  [parameter-added-optional] GET /customers > parameters > query:page_size
      Optional parameter query:page_size was added
  [response-status-added] GET /customers > response 429
      Response 429 was added
  [request-property-added] POST /customers > request > application/json > body.tax_id
      Optional request property 'tax_id' was added
```

Note the multiplier: removing one property from the shared `Customer` schema shows up as 4 breaking
changes because 4 operations return it. That is the client's view, and it is the right count to report.

The same diff as Markdown is checked in at [`examples/expected-report.md`](examples/expected-report.md).
CI regenerates it and fails if the output drifts.

## Quickstart

```bash
git clone https://github.com/gharvey135/api-contract-diff
cd api-contract-diff
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q

api-contract-diff examples/customers-v1.yaml examples/customers-v2.yaml
api-contract-diff examples/customers-v1.yaml examples/customers-v2.yaml --format json
api-contract-diff examples/customers-v1.yaml examples/customers-v2.yaml --format markdown --fail-on warning
```

| Flag | Values | Default |
| --- | --- | --- |
| `--format` | `text`, `json`, `markdown` | `text` |
| `--fail-on` | `breaking`, `warning`, `none` | `breaking` |

Exit codes: `0` nothing at or above the threshold, `1` at least one change at or above it, `2` a spec
could not be loaded (missing file, bad syntax, OpenAPI 2.0, remote `$ref`).

## Gate a pull request in GitHub Actions

Compare the spec on the PR branch against the one on the base branch. Breaking changes fail the job;
the Markdown report is posted to the job summary so reviewers see exactly what tripped it.

```yaml
name: api-contract

on:
  pull_request:
    paths: ["openapi.yaml"]

jobs:
  contract:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install git+https://github.com/gharvey135/api-contract-diff
      - name: Fetch baseline spec
        run: git show origin/${{ github.base_ref }}:openapi.yaml > /tmp/base.yaml
      - name: Diff contract
        run: |
          api-contract-diff /tmp/base.yaml openapi.yaml --format markdown --fail-on none >> "$GITHUB_STEP_SUMMARY"
          api-contract-diff /tmp/base.yaml openapi.yaml --fail-on breaking
```

Teams doing a deliberate major version bump can pass `--fail-on none` on that one PR, or change the
threshold per branch. The point is that a breaking change requires a decision, not that it is impossible.

## Rule table

Severity is decided in one place, [`api_contract_diff/rules.py`](api_contract_diff/rules.py). The
differ emits rule ids; it never picks a severity itself. This table is maintained by hand to match that file.

| Rule | Severity | Why it breaks clients |
| --- | --- | --- |
| `path-removed` | BREAKING | Every client calling the path gets 404. |
| `operation-removed` | BREAKING | Clients using that method on the path get 405 or 404. |
| `parameter-removed` | BREAKING | Servers typically reject or silently ignore the value; either way client intent is lost. |
| `parameter-required-added` | BREAKING | Existing requests that omit it now fail validation. |
| `parameter-type-changed` | BREAKING | Values that used to validate are now rejected, and typed client SDKs no longer compile. |
| `parameter-enum-value-removed` | BREAKING | Clients still sending the removed value get a validation error. |
| `request-body-required-added` | BREAKING | Requests that legitimately sent no body now fail. |
| `request-content-type-removed` | BREAKING | Clients sending that media type get 415. |
| `request-required-property-removed` | BREAKING | Clients still send it; strict servers reject unknown fields and lenient ones drop data. |
| `request-property-required-added` | BREAKING | Payloads that omitted the field now fail validation. |
| `request-property-added-required` | BREAKING | No existing client sends it, so every existing request fails validation. |
| `response-status-removed` | BREAKING | Client code branches on status; an undocumented status lands in the error path. |
| `response-content-type-removed` | BREAKING | Clients negotiating that media type get 406 or an unparseable body. |
| `response-property-removed` | BREAKING | Clients reading the field get null, KeyError, or a deserialization failure. |
| `response-property-required-removed` | BREAKING | Clients that treat the field as always present now hit nulls. |
| `property-type-changed` | BREAKING | Typed deserializers fail and untyped code does the wrong arithmetic or comparison. |
| `enum-value-removed` | BREAKING | Clients still sending it are rejected; clients switching on it lose a branch. |
| `response-property-added` | WARNING | Clients with strict deserialization (fail on unknown fields) will break. |
| `request-optional-property-removed` | WARNING | Clients still sending it get either a rejection or silent data loss. |
| `deprecated-added` | WARNING | Not breaking today, but it is the announcement of a future removal. |
| `enum-value-added` | WARNING | Clients with exhaustive switch statements or strict enum parsing will fail on the new value. |
| `parameter-enum-value-added` | WARNING | Harmless for senders, but responses filtered by the new value may surprise consumers. |
| `format-changed` | WARNING | Same JSON type, but SDK generators map formats to different native types. |
| `required-description-changed` | WARNING | Wording changes on required inputs often signal a semantic change worth a human look. |
| `path-added` | INFO | Purely additive. |
| `operation-added` | INFO | Purely additive. |
| `parameter-added-optional` | INFO | Existing requests are unaffected. |
| `parameter-required-removed` | INFO | Existing requests that send it keep working. |
| `request-body-required-removed` | INFO | Existing requests keep working. |
| `request-content-type-added` | INFO | Purely additive. |
| `request-property-added` | INFO | Existing payloads remain valid. |
| `request-property-required-removed` | INFO | Existing payloads remain valid. |
| `response-status-added` | INFO | Additive, though clients should handle it. |
| `response-content-type-added` | INFO | Purely additive. |
| `response-property-required-added` | INFO | A stronger promise to clients. |
| `description-changed` | INFO | Documentation only. |
| `deprecated-removed` | INFO | Documentation only. |

Two policy calls worth flagging. A new optional property is WARNING in a response (strict deserializers
fail on unknown fields) but INFO in a request (existing payloads stay valid). A description change is
WARNING when the element is required and INFO otherwise, because reworded required inputs usually mean
the semantics moved.

## Architecture

```text
old.yaml ──> loader ──┐
                      ├──> differ ──> [Change] ──> rules (severity) ──> report ──> stdout
new.yaml ──> loader ──┘                                                   │
                                                                          └──> cli exit code
```

| Module | Responsibility | Size |
| --- | --- | --- |
| `loader.py` | Parse JSON or YAML, reject non-3.x, inline local `$ref`, cut cycles | ~110 lines |
| `differ.py` | Walk paths, operations, parameters, request bodies, responses, schemas; emit `Change` | ~350 lines |
| `rules.py` | 37 rules: id, severity, title, and why it breaks clients | ~250 lines |
| `report.py` | Text, JSON, and Markdown renderers, grouped BREAKING first | ~130 lines |
| `cli.py` | argparse, `--format`, `--fail-on`, exit codes | ~60 lines |

Traversal: `paths` -> HTTP methods -> merged path-level and operation-level parameters (keyed by
`in:name`) -> `requestBody.content` -> `responses[status].content` -> schema. Schemas recurse through
`properties` and `items`, and pairwise through `allOf`, `oneOf`, `anyOf` when the branch count matches.
Every schema walk carries a direction (request or response) because the same edit means different
things on each side.

## Design decisions

- **Inline `$ref` before diffing, rather than diffing components.** Clients do not consume
  `components/schemas/Customer`; they consume `GET /customers/{id}` returning it. Diffing at the
  operation level reports each affected surface, which is the count that matters for an impact
  assessment. The cost is duplicate lines when a shared schema changes; that is accepted.
- **Direction-aware schema rules.** Removing a property from a request is a WARNING (optional) or
  BREAKING (required); removing it from a response is always BREAKING. A generic "property removed"
  rule would either over-fail or under-fail. The differ passes `request` or `response` down every
  recursion.
- **Severity lives in a table, not in the walker.** `rules.py` is 37 data records. A team that
  disagrees with a classification edits one line and the test suite tells them what moved. Unknown
  rule ids raise at emit time so a typo cannot silently drop a finding.
- **Cycles are cut, not expanded.** `Owner.pets[].owner` would recurse forever. The loader leaves the
  inner `$ref` in place once a pointer is already on the resolution stack, and the differ treats that
  marker as opaque. One level of cyclic structure is compared; deeper levels are assumed unchanged.
- **PyYAML is the only dependency.** No jsonschema, no openapi-spec-validator. Loading, pointer
  resolution, and diffing are about 900 lines of standard-library Python plus one YAML parser, which keeps the CI install
  under 5 seconds and the audit surface small.

## Limitations

- No remote or file `$ref`. Bundle the document into one file first (for example with
  `redocly bundle`). Remote refs raise a clear `LoaderError` rather than being skipped.
- OpenAPI 3.0 and 3.1 only. Swagger 2.0 documents are rejected with exit code 2.
- `oneOf`, `anyOf`, and `allOf` are compared pairwise by index when both sides have the same number
  of branches, and skipped otherwise. There is no semantic subset check.
- No diff of `securitySchemes`, `servers`, response `headers`, `links`, `callbacks`, or `webhooks`.
- `nullable`, `additionalProperties`, `minimum`, `maxLength`, and `pattern` are not compared. A
  tightened constraint is a real breaking change that this tool does not yet see.
- Type comparison is string equality after normalisation. `integer` -> `number` is reported as
  breaking even though it widens; a nuance table would be a reasonable next step.
- Parameters declared with `content` instead of `schema` are compared only by presence and required
  flag.
