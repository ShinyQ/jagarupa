# Error codes (014)

All codes use the 001 error envelope and have `errors.*` keys in `messages/{id,en}.json` (i18n parity test). Admission codes of item runs (006, 005, 008, 001) are stored on the item as `attention.code` and reuse their existing messages.

| Code | HTTP | When | details |
|---|---|---|---|
| `PLAN_NOT_FOUND` | 404 | plan id missing or of another tenant (no disclosure) | |
| `PLAN_ITEM_NOT_FOUND` | 404 | item id not in the plan | |
| `CUSTOM_MOMENT_NOT_FOUND` | 404 | custom moment missing or of another tenant | |
| `PLAN_STALE` | 412 | `If-Match` does not match the current plan version | `{etag}` |
| `PLAN_LIMIT_REACHED` | 409 | more than 3 active plans (demo 1) | `{max}` |
| `PLAN_TOO_MANY_ITEMS` | 422 | more than 24 items (demo 3) | `{max}` |
| `DEMO_PLAN_LIMIT` | 409 | demo session over its item or active plan cap | `{maxItems, maxActivePlans}` |
| `PLAN_NOT_EDITABLE` | 409 | plan is `completed` or `cancelled`, or delete of a non-draft plan | `{state}` |
| `PLAN_ITEM_NOT_EDITABLE` | 409 | edit or remove of an item that is queued, running or finished | `{state}` |
| `PLAN_ITEM_DUPLICATE` | 422 | the same occurrence and product twice in one plan | `{occurrenceId}` |
| `MOMENT_DATE_UNSET` | 422 | configured moment without a date for that year | `{momentId, year}` |
| `MOMENT_OUT_OF_PERIOD` | 422 | occurrence outside the plan period or more than 3 months ahead | `{maxMonths}` |
| `PLAN_ESTIMATE_STALE` | 409 | confirm with an old `estimateKey` (prices, engine or briefs changed) | |
| `PLAN_ESTIMATE_UNAVAILABLE` | 503 | an item estimate could not be computed (engine catalog unavailable) | `{itemId}` |
| `PLAN_PRECHECK_BLOCKED` | 422 | confirm while any item has a BLOCKER finding or a G1 block | `{itemIds}` |
| `PLAN_MAJOR_UNCONFIRMED` | 422 | confirm while an item has an unconfirmed MAJOR finding | `{itemIds}` |
| `PLAN_ITEMS_NOT_READY` | 422 | confirm while an item has a product, engine or date issue | `{itemIds}` |
| `PLAN_CREDITS_INSUFFICIENT` | 402 | balance below the earliest item's maximum credits | `{available, required}` |
| `PLAN_PRECHECK_UNAVAILABLE` | 503 | G1 or pre-check service unavailable (fail closed) | |
| `CUSTOM_MOMENT_LIMIT` | 409 | more than 10 custom moments | `{max}` |
| `CUSTOM_MOMENT_INVALID` | 422 | name length, date in the past, range over 14 days or beyond 12 months | `{field}` |
| `CUSTOM_MOMENT_BLOCKED` | 422 | the input gate blocked the name | `{reasonCode}` |
| `CUSTOM_MOMENT_IN_USE` | 409 | delete or date change while an unfinished item uses it | |
| `DEMO_READ_ONLY` | 403 | demo session writing settings or custom moments (001 code reused) | |
| `PLANNER_PERIOD_INVALID` | 422 | calendar `from` in the past or more than 12 months ahead | |

Item attention codes (stored on items, not HTTP errors): `INSUFFICIENT_CREDITS` (001, shown as waiting credits), `G1_BLOCKED`, `RULES_BLOCKER`, `RULES_MAJOR_UNCONFIRMED`, `PRODUCT_NOT_READY`, `BRAND_KIT_NONE`, `IMAGE_ENGINE_UNAVAILABLE`, `MOMENT_REMOVED`, `WINDOW_MISSED`, `PLAN_ESTIMATE_CHANGED` (item max credits rose above the confirmed estimate; re-confirm via retry), `RUN_FAILED`, `SAFETY_BLOCKED`, `TENANT_SUSPENDED`.
