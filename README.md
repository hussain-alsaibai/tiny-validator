# tiny-validator — Zero-Dependency Input Validation
[![CI](https://github.com/hussain-alsaibai/tiny-validator/actions/workflows/ci.yml/badge.svg)](https://github.com/hussain-alsaibai/tiny-validator/actions/workflows/ci.yml)

> **Like Pydantic, but in one file. Zero dependencies.**

[![version 0.7.5](https://img.shields.io/badge/version-0.7.5-blue)](https://github.com/hussain-alsaibai/tiny-validator)
[![CI](https://github.com/hussain-alsaibai/tiny-validator/actions/workflows/ci.yml/badge.svg)](https://github.com/hussain-alsaibai/tiny-validator/actions/workflows/ci.yml)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](tiny_validator.py)
[![Part of the tiny-* ecosystem](https://img.shields.io/badge/tiny--*-ecosystem-purple.svg)](#ecosystem)

`tiny-validator` is a single-file, declarative input validation library. No Pydantic, no marshmallow, no attrs. Pure Python — chainable field types, nested schemas, defaults, and structured error reporting.

## ✨ Features

- **🪶 Zero dependencies** — stdlib `re` only
- **📦 Single file** — drop `tiny_validator.py` anywhere
- **🧱 Declarative schemas** — `Schema({...})` with `fields.*` namespace
- **🎯 12+ field types** — string, integer, float, boolean, list, dict, email, URL, UUID, date, datetime, decimal
- **🪆 Nested schemas** — `fields.Dict(schema=...)` for objects
- **🛡️ Strict mode** — reject unknown fields
- **🎁 Defaults** — built into Field
- **🚨 Structured errors** — `ValidationError.errors` is a list of `{path, message}`
- **🎀 Decorator** — `@validate(body=..., query=..., headers=...)`
- **🧬 JSON Schema import** — `json_schema()` / `from_json_schema()` for MCP tool contracts
- **📦 Batch validation** — `schema.validate_many(items)` splits valid/invalid
- **🩹 Partial validation** — `schema.partial()` ignores unknown fields

## 📦 Installation

```bash
# From GitHub (recommended -- not yet on PyPI)
pip install https://github.com/hussain-alsaibai/tiny-validator/releases/download/v0.7.5/tiny_validator-0.7.5-py3-none-any.whl
# or, from source (needs git + a build step):
# pip install git+https://github.com/hussain-alsaibai/tiny-validator.git
```

Or just copy `tiny_validator.py` into your project — it is a single file with
zero dependencies.

<!-- NOTE: the name `tiny-validator` is currently unclaimed on PyPI. This
project is not published there yet, so use the GitHub URL above. -->

## 🚀 Quick Start

```python
from tiny_validator import Schema, fields, ValidationError, validate

user_schema = Schema({
    "name": fields.String(min_length=1, max_length=100),
    "email": fields.Email(),
    "age":  fields.Integer(min_value=0, max_value=150, required=False),
    "role": fields.String(choices=["admin", "user"]),
}, strict=True)

try:
    clean = user_schema({"name": "Hussain", "email": "h@x.co", "role": "admin"})
except ValidationError as exc:
    print(exc.errors)
```

## 🎀 Async Validation

```python
from tiny_validator import AsyncField, AsyncValidator, fields

async def check_repo(value: str) -> str | None:
    """Return None if valid, error string if not."""
    exists = await github_api.repo_exists(value)
    return None if exists else "repository not found"

schema = AsyncValidator({
    "repo": AsyncField(validator_fn=check_repo),
    "limit": fields.Integer(default=10),
})

errors = await schema.validate({"repo": "owner/name"})
# [] if repo exists, else [{"path": "repo", "message": "repository not found"}]

# Raises ValidationError like Schema
result = await schema({"repo": "owner/name"})
```

## 🧬 JSON Schema import

For MCP tools and external contracts that already speak JSON Schema:

```python
from tiny_validator import json_schema, from_json_schema

# From a dict
js = {
    "type": "object",
    "properties": {
        "name":  {"type": "string", "minLength": 1},
        "age":   {"type": "integer", "minimum": 0},
        "email": {"type": "string", "format": "email"},
    },
    "required": ["name", "email"],
    "additionalProperties": False,
}
validator = json_schema(js)
errors = validator.validate({"name": "Alice", "email": "alice@example.com"})

# From a JSON string
schema = from_json_schema('{"type": "object", "properties": {"x": {"type": "integer"}}}')
```

### 🧾 Export a Schema back to JSON Schema

`to_json_schema()` is the inverse direction — useful for publishing an
OpenAPI 3.1 document or an MCP tool definition from the Schema that actually
enforces the rules.

```python
import tiny_validator as tv
from tiny_validator import Schema, fields

schema = Schema({
    "slug":  fields.Slug(),
    "ip":    fields.IP(version=4),
    "color": fields.HexColor(),
}, strict=True)

print(tv.to_json_schema(schema))
```

```json
{
  "type": "object",
  "properties": {
    "slug":  {"type": "string", "pattern": "^[a-z0-9]+(?:-[a-z0-9]+)*$"},
    "ip":    {"type": "string", "format": "ipv4"},
    "color": {"type": "string", "pattern": "^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$"}
  },
  "required": ["slug", "ip", "color"],
  "additionalProperties": false
}
```

The round trip is strict in both directions, which is the property worth
checking if you generate clients from the export:

```python
imported = tv.from_json_schema(tv.to_json_schema(schema))
imported({"slug": "ok", "ip": "10.0.0.1", "color": "#fff"})   # accepted

try:
    imported({"slug": "Not A Slug", "ip": "::1", "color": "red"})
except tv.ValidationError as exc:
    print([e["path"] for e in exc.errors])   # ['slug', 'ip', 'color']
```

That works for `enum` as of 0.7.5. Before it, `from_json_schema` enforced an
imported enum but never recorded it, so re-exporting produced a schema with no
`enum` and every consumer downstream accepted any value — while the Schema in
memory still rejected it. If you rely on an import → export → publish path,
assert on the exported document, not only on a validation call:

```python
doc = {"type": "object",
       "properties": {"role": {"type": "string", "enum": ["admin", "user"]}}}
assert tv.to_json_schema(tv.from_json_schema(doc))["properties"]["role"]["enum"] == ["admin", "user"]
```

Custom lambda validators (`add_validator(...)`) cannot be expressed in JSON
Schema and are **not** exported. If a constraint matters to a downstream
consumer, express it through a field kwarg (`min_length`, `pattern`,
`choices`, `min_value`) rather than a lambda.

## 📦 Batch validation

Validate a list of items and split into valid/invalid buckets:

```python
from tiny_validator import Schema, fields

schema = Schema({
    "name":  fields.String(min_length=1),
    "email": fields.Email(),
})

result = schema.validate_many([
    {"name": "Alice", "email": "alice@example.com"},
    {"name": "",      "email": "bad"},
])
# result["valid"]   = [first_item]
# result["invalid"] = [{"item": bad_item, "errors": [...]}]
```

## 🩹 Partial validation

Ignore unknown fields when the source might include extras (e.g. webhook payloads):

```python
from tiny_validator import Schema, fields

schema = Schema({"name": fields.String(min_length=1)})

partial = schema.partial()
errors = partial.validate({"name": "Alice", "extra": "ignored"})
# errors == []  (extra field is dropped)
```

## 🎀 Decorator

```python
@validate(
    body=Schema({"query": fields.String(min_length=3), "limit": fields.Integer(default=10)}),
    query=Schema({"lang": fields.String(choices=["en", "ar"], required=False)}),
)
def search_handler(body, query):
    return {"q": body["query"], "limit": body["limit"]}
```

## 🧱 Field Reference

| Field | Common kwargs |
|---|---|
| `String` | `min_length`, `max_length`, `pattern`, `choices`, `case_insensitive` |
| `Integer` | `min_value`, `max_value`, `choices` |
| `Float` | `min_value`, `max_value`, `allow_int` |
| `Boolean` | — |
| `AsyncField(validator_fn)` | `required`, `default` — async field with ``await``-able validator |
| `List(item_field=…)` | `min_length`, `max_length`, `unique` |
| `Dict(schema=…)` | `required` (alias `Object`) |
| `Email` / `Url` / `Uuid` | (all extend String) |
| `Date` / `DateTime` | (ISO-8601 strings) |
| `Decimal` | `min_value`, `max_value`, `max_digits`, `decimal_places` |
| `Any` | `nullable=True` by default |

All fields accept `required=True/False`, `default=...`, and `nullable=True/False`.

`required` and `nullable` are independent: `required=False` means the key may be
**absent**; `nullable=True` means the key may be **present with value `null`**.
A field with `default=None` is nullable automatically, because a `None` default
*means* "absent is null".

```python
schema = Schema({
    "nickname": fields.String(required=False, nullable=True),  # absent OR null
    "tags":     fields.List(fields.String(), required=False, default=None),
})
assert schema({}) == {"tags": None}   # neither key is an error
```

Nullability round-trips through JSON Schema: the exporter emits
`"nullable": true`, and the importer honours both that and the standard
`{"type": ["string", "null"]}` union.

## 🛡️ Error Shape

```python
exc.errors == [
    {"path": "user.email", "message": "value must be a valid email address"},
    {"path": "user.age",   "message": "value must be <= 150"},
]

exc.to_dict() == {
    "error": "validation_failed",
    "details": [
        {"path": "user.email", "message": "value must be a valid email address"},
        ...
    ],
}
```

## Agent Workflow Fit

`tiny-validator` works well for agent-built services where bad inputs should fail early and explain themselves:

- **Webhook payload gates** — validate provider callbacks before they reach handlers.
- **Tool-call contracts** — check JSON arguments before running filesystem, browser, or GitHub actions.
- **Bounty repro inputs** — keep proof-of-concept scripts honest with strict, readable schemas.
- **Config and env checks** — validate generated config dictionaries before a cron job starts.

Pair it with `tiny-router` for HTTP endpoints, `tiny-cli` for operator commands, and `tiny-secret` when validation errors must avoid leaking sensitive values.

### JSON Schema tool contracts

Use `from_json_schema()` when a tool, MCP server, or generated config already
describes its arguments as JSON Schema:

```python
from tiny_validator import from_json_schema

schema = from_json_schema({
    "type": "object",
    "required": ["repo", "limit"],
    "properties": {
        "repo": {"type": "string", "pattern": r"^[^/]+/[^/]+$"},
        "limit": {"type": "integer", "minimum": 1, "maximum": 20},
        "include_closed": {"type": "boolean", "default": False},
    },
    "additionalProperties": False,
})

args = schema({"repo": "hussain-alsaibai/tiny-validator", "limit": 5})
```

The bridge intentionally supports a practical subset and raises `ValueError`
for unsupported keywords, so tool-call validation fails loudly instead of
silently accepting a partial contract.

See also:

- [Tool-Call Contracts With tiny-validator](reports/2026-07-09-tool-call-contracts.md) — validating agent tool arguments before filesystem, browser, GitHub, or cloud side effects.
- [Agent Output Guards With tiny-validator](reports/2026-07-11-agent-output-guards.md) — checking generated plans, patches, and tool payloads before they reach side-effecting tools.
- [JSON Schema Tool Contracts With tiny-validator](reports/2026-07-13-json-schema-tool-contracts.md) — validating MCP-style tool arguments with a zero-dependency schema bridge.
- [Schema Drift Repair Loops With tiny-validator](reports/2026-07-14-schema-drift-repair-loops.md) — turning validation failures into safe, inspectable repair prompts for agent outputs and tool payloads.
- [Agent Capability Contracts With tiny-validator](reports/2026-07-17-agent-capability-contracts.md) — strict schemas for MCP tools, GitHub actions, cron jobs, and other side-effecting capabilities.

## 📊 Comparison

| Feature | **tiny-validator** | Pydantic v2 | marshmallow |
|---|---|---|---|
| Dependencies | **0** | 0 (core) | 0 (core) |
| File count | **1** | multiple | multiple |
| Type-driven | ❌ (declarative) | ✅ | ❌ |
| Strict mode | ✅ | ✅ | ✅ |
| Nested schemas | ✅ | ✅ | ✅ |
| Decorator | ✅ | (depends) | ❌ |
| Email / URL / UUID | ✅ | ✅ (str + format) | needs extra |
| Startup time | <10 ms | ~200 ms | ~50 ms |

**Use `tiny-validator` when** you want fast, transparent, no-surprise validation, and you don't need Pydantic's serialization/deserialization, model export, or computed fields.

## 🧪 Testing

```bash
python test_tiny_validator.py -v
```


## MCP sidecar (v0.5.0)

Validation for the [Model Context Protocol](https://modelcontextprotocol.io) server-manifest format lives in the opt-in sidecar module `tiny_validator_mcp.py`. The core package stays at zero dependencies; importing the sidecar only pulls in `tiny_validator` (already a dependency).

```python
from tiny_validator import Schema, String
from tiny_validator_mcp import McpServer, McpTool, validate_mcp_manifest

server = McpServer(
    name="my-mcp",
    version="0.1.0",
    title="My MCP Server",
    tools=[McpTool(name="echo", description="Echo the input back to the caller.",
                    input_schema=Schema({"text": String(min_length=1)}))],
    metrics=["mcp_my_mcp_calls_total", "mcp_my_mcp_latency_seconds_bucket"],
)
errors = validate_mcp_manifest(server.to_dict())
assert not errors
```

The sidecar validates three layers: (1) structural via SERVER_SCHEMA, (2) per-element via TOOL_SCHEMA/RESOURCE_SCHEMA/PROMPT_SCHEMA, (3) metric labels via metric_label_check, enforcing the de-facto `mcp_<server>_<unit>_(total|bucket|sum|count|created|info)` pattern.

See `tiny_validator_mcp.py` for the full API and `test_v050_mcp.py` for 39 tests covering it.

## Ecosystem

Part of the **tiny-*** zero-dependency toolkit for Python agent infrastructure:

- [**tiny-router**](https://github.com/hussain-alsaibai/tiny-router) — HTTP router, 76K req/s
- [**tiny-log**](https://github.com/hussain-alsaibai/tiny-log) — structured logging
- [**tiny-validator**](https://github.com/hussain-alsaibai/tiny-validator) — input validation, 247K val/s (v0.2.0: JSON Schema import, batch/partial)
- [**tiny-config**](https://github.com/hussain-alsaibai/tiny-config) — layered config loader (v0.2.0: validation, secrets, profiles)
- [**tiny-cli**](https://github.com/hussain-alsaibai/tiny-cli) — CLI builder with colors
- [**fast-cache**](https://github.com/hussain-alsaibai/fast-cache) — LRU + TTL + SWR cache
- [**tiny-rate**](https://github.com/hussain-alsaibai/tiny-rate) — rate limiter (token / fixed / sliding)
- [**tiny-retry**](https://github.com/hussain-alsaibai/tiny-retry) — retry + backoff + circuit breaker
- [**tiny-pool**](https://github.com/hussain-alsaibai/tiny-pool) — ThreadPool + AsyncPool
- [**tiny-agent**](https://github.com/hussain-alsaibai/tiny-agent) — zero-dep agent framework
- [**tiny-mcp**](https://github.com/hussain-alsaibai/tiny-mcp)
- [**tiny-mcp-skel**](https://github.com/hussain-alsaibai/tiny-mcp-skel) - stdlib-only MCP server skeleton (combines tiny-router blueprints + tiny-validator McpServer schema, ships today). — Model Context Protocol
- [**tiny-embed**](https://github.com/hussain-alsaibai/tiny-embed) — embeddings + vector search
- [**tiny-compose**](https://github.com/hussain-alsaibai/tiny-compose) — Stack any decorators in any order, declaratively
- [**tiny-trace**](https://github.com/hussain-alsaibai/tiny-trace) — OTel-compatible tracing, sync + async, W3C propagation
- [**tiny-secret**](https://github.com/hussain-alsaibai/tiny-secret) — Zero-dep secret loader + redacting printer
- [**tiny-cron**](https://github.com/hussain-alsaibai/tiny-cron) — cron-style scheduler + intervals
- [**tiny-flags**](https://github.com/hussain-alsaibai/tiny-flags) — feature flags, percentage rollout
- [**tiny-queue**](https://github.com/hussain-alsaibai/tiny-queue) — persistent FIFO queue, retries
- [**tiny-metrics**](https://github.com/hussain-alsaibai/tiny-metrics) — Prometheus-compatible metrics
- [**tiny-timeout**](https://github.com/hussain-alsaibai/tiny-timeout) — hard timeouts + cooperative deadlines
- [**tiny-idempotency**](https://github.com/hussain-alsaibai/tiny-idempotency) — Stripe-style idempotency keys
- [**tiny-budget**](https://github.com/hussain-alsaibai/tiny-budget) — runtime cost + token enforcement for AI agents
- [**tiny-eventbus**](https://github.com/hussain-alsaibai/tiny-eventbus) — durable pub/sub with JSONL replay
- [**snapdb**](https://github.com/hussain-alsaibai/snapdb) — embedded DB
- [**tiny-a11y**](https://github.com/hussain-alsaibai/tiny-a11y) — accessibility checks driven by PERSONAS, not rule ids
- [**tiny-a11y-extension**](https://github.com/hussain-alsaibai/tiny-a11y-extension) — see your page through someone else's eyes
- [**tiny-mcp-filter**](https://github.com/hussain-alsaibai/tiny-mcp-filter) — tool-call filtering for MCP servers

21 repos, ~14,700 LOC, zero dependencies across the entire stack. All single-file, MIT, fully type-hinted. Built by [OpenClaw](https://github.com/hussain-alsaibai).

## License

MIT — see [LICENSE](LICENSE).
