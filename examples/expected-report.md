# API contract diff

`examples/customers-v1.yaml` -> `examples/customers-v2.yaml`

| Severity | Count |
| --- | ---: |
| BREAKING | 14 |
| WARNING | 15 |
| INFO | 5 |

## BREAKING (14)

| Rule | Location | Change |
| --- | --- | --- |
| `parameter-removed` | `GET /customers > parameters > query:limit` | Parameter query:limit was removed |
| `parameter-enum-value-removed` | `GET /customers > parameters > query:status` | Enum value 'suspended' was removed |
| `response-property-removed` | `GET /customers > response 200 > application/json > body.data[].phone` | Response property 'phone' was removed |
| `enum-value-removed` | `GET /customers > response 200 > application/json > body.data[].status` | Enum value 'suspended' was removed |
| `parameter-required-added` | `POST /customers > parameters > header:Idempotency-Key` | Required parameter header:Idempotency-Key was added |
| `request-property-required-added` | `POST /customers > request > application/json > body.phone` | Property 'phone' became required |
| `response-property-removed` | `POST /customers > response 201 > application/json > body.phone` | Response property 'phone' was removed |
| `enum-value-removed` | `POST /customers > response 201 > application/json > body.status` | Enum value 'suspended' was removed |
| `operation-removed` | `DELETE /customers/{customerId}` | Operation DELETE /customers/{customerId} was removed |
| `response-status-removed` | `GET /customers/{customerId} > response 401` | Response 401 was removed |
| `response-property-removed` | `GET /customers/{customerId} > response 200 > application/json > body.phone` | Response property 'phone' was removed |
| `enum-value-removed` | `GET /customers/{customerId} > response 200 > application/json > body.status` | Enum value 'suspended' was removed |
| `response-property-removed` | `PATCH /customers/{customerId} > response 200 > application/json > body.phone` | Response property 'phone' was removed |
| `enum-value-removed` | `PATCH /customers/{customerId} > response 200 > application/json > body.status` | Enum value 'suspended' was removed |

## WARNING (15)

| Rule | Location | Change |
| --- | --- | --- |
| `parameter-enum-value-added` | `GET /customers > parameters > query:status` | Enum value 'closed' was added |
| `response-property-added` | `GET /customers > response 200 > application/json > body.data[].balance` | Response property 'balance' was added |
| `enum-value-added` | `GET /customers > response 200 > application/json > body.data[].status` | Enum value 'closed' was added |
| `response-property-added` | `POST /customers > response 201 > application/json > body.balance` | Response property 'balance' was added |
| `enum-value-added` | `POST /customers > response 201 > application/json > body.status` | Enum value 'closed' was added |
| `response-property-added` | `GET /customers/{customerId} > response 200 > application/json > body.balance` | Response property 'balance' was added |
| `enum-value-added` | `GET /customers/{customerId} > response 200 > application/json > body.status` | Enum value 'closed' was added |
| `response-property-added` | `PATCH /customers/{customerId} > response 200 > application/json > body.balance` | Response property 'balance' was added |
| `enum-value-added` | `PATCH /customers/{customerId} > response 200 > application/json > body.status` | Enum value 'closed' was added |
| `deprecated-added` | `GET /customers/{customerId}/payment-methods` | Marked deprecated |
| `response-property-added` | `GET /customers/{customerId}/payment-methods > response 200 > application/json > body.data[].brand` | Response property 'brand' was added |
| `enum-value-added` | `GET /customers/{customerId}/payment-methods > response 200 > application/json > body.data[].type` | Enum value 'wallet' was added |
| `required-description-changed` | `POST /customers/{customerId}/payment-methods > request > application/json > body.token` | Description changed ("Single-use token from the Ledgerline.js client library." -> "Single-use token from Ledgerline.js or the mobile SDKs.") |
| `response-property-added` | `POST /customers/{customerId}/payment-methods > response 201 > application/json > body.brand` | Response property 'brand' was added |
| `enum-value-added` | `POST /customers/{customerId}/payment-methods > response 201 > application/json > body.type` | Enum value 'wallet' was added |

## INFO (5)

| Rule | Location | Change |
| --- | --- | --- |
| `path-added` | `/customers/{customerId}/archive` | Path /customers/{customerId}/archive was added |
| `description-changed` | `GET /customers` | Operation summary changed ("List customers" -> "List customers (paginated)") |
| `parameter-added-optional` | `GET /customers > parameters > query:page_size` | Optional parameter query:page_size was added |
| `response-status-added` | `GET /customers > response 429` | Response 429 was added |
| `request-property-added` | `POST /customers > request > application/json > body.tax_id` | Optional request property 'tax_id' was added |
