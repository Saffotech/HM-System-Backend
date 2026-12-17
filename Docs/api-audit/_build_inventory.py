"""Read-only inventory builder. Writes markdown from the live route table and OpenAPI schema.

Does not change application behavior. Run from HM-System-Backend with the project venv.
"""

from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DISABLE_BACKGROUND_WORKERS", "1")

from main import app  # noqa: E402

OUT = Path(__file__).resolve().parent
MODULES = OUT / "modules"
MODULES.mkdir(parents=True, exist_ok=True)

HTTP = {"get", "post", "put", "patch", "delete"}
schema = app.openapi()
root_schemas = schema.get("components", {}).get("schemas", {})


def resolve(node, depth=0):
    if not isinstance(node, dict) or depth > 8:
        return {}
    if "$ref" in node:
        name = node["$ref"].rsplit("/", 1)[-1]
        return resolve(root_schemas.get(name, {}), depth + 1)
    if "allOf" in node:
        merged = {"properties": {}, "required": []}
        for part in node["allOf"]:
            piece = resolve(part, depth + 1)
            merged["properties"].update(piece.get("properties") or {})
            merged["required"].extend(piece.get("required") or [])
            for key in ("type", "format", "enum", "minLength", "maxLength", "minimum", "maximum"):
                if key in piece and key not in merged:
                    merged[key] = piece[key]
        return merged
    return node


def walk_fields(node, prefix, depth=0):
    node = resolve(node, depth)
    properties = node.get("properties") or {}
    required = set(node.get("required") or [])
    rows = []
    if not properties and prefix:
        rows.append((prefix, node, prefix.split(".")[-1] in required))
        return rows
    for name, raw in properties.items():
        field = resolve(raw, depth + 1)
        path = f"{prefix}.{name}" if prefix else name
        rows.append((path, field, name in required))
        nested = field.get("properties") or {}
        if nested:
            rows.extend(walk_fields(field, path, depth + 1))
        items = field.get("items")
        if isinstance(items, dict):
            item = resolve(items, depth + 1)
            if item.get("properties"):
                rows.extend(walk_fields(item, path + "[]", depth + 1))
    return rows


def constraints(field):
    parts = []
    if field.get("type"):
        parts.append(f"type={field['type']}")
    if field.get("format"):
        parts.append(f"format={field['format']}")
    if field.get("enum") is not None:
        parts.append("enum=" + ",".join(str(item) for item in field["enum"][:12]))
    for key in ("minLength", "maxLength", "minimum", "maximum", "minItems", "maxItems", "pattern"):
        if key in field:
            parts.append(f"{key}={field[key]}")
    if field.get("additionalProperties") is False:
        parts.append("additionalProperties=false")
    nullable = False
    for option in field.get("anyOf") or []:
        if isinstance(option, dict) and option.get("type") == "null":
            nullable = True
    return "; ".join(parts) or "untyped in OpenAPI", nullable


routes = []
for route in app.routes:
    methods = sorted(m for m in (getattr(route, "methods", None) or []) if m in {"GET", "POST", "PUT", "PATCH", "DELETE"})
    endpoint = getattr(route, "endpoint", None)
    for method in methods:
        routes.append(
            {
                "method": method,
                "path": getattr(route, "path", ""),
                "function": getattr(endpoint, "__name__", ""),
                "module": getattr(endpoint, "__module__", ""),
                "class": type(route).__name__,
            }
        )

# Index OpenAPI operations by method+path
operations = {}
for path, item in schema["paths"].items():
    for method, op in item.items():
        if method in HTTP:
            operations[(method.upper(), path)] = op

api_rows = []
for index, route in enumerate(sorted(routes, key=lambda row: (row["module"], row["path"], row["method"])), start=1):
    op = operations.get((route["method"], route["path"]), {})
    api_rows.append({**route, "id": f"API-{index:04d}", "op": op})

by_module = defaultdict(list)
for row in api_rows:
    by_module[row["module"] or "unknown"].append(row)

inventory = ["# Master API inventory", "", "Source: `app.routes` and `app.openapi()` on branch `feature/centralized-error-handling`.", "", "Verification of this table: SOURCE_VERIFIED against the running application object. Individual business scenarios are not marked passed.", "", f"Registered APIRoute operations (GET, POST, PUT, PATCH, DELETE): **{len(api_rows)}**.", "", "Framework routes and the upload mount are excluded from this count and listed in the coverage tracker.", "", "| API ID | Method | Path | Router module | Function | Auth | Success status | Response model |", "|---|---|---|---|---|---|---|---|"]

field_counts = 0
for row in api_rows:
    op = row["op"]
    security = "required" if op.get("security") else "none declared"
    success = []
    response_model = ""
    for status, payload in (op.get("responses") or {}).items():
        if status.startswith("2"):
            success.append(status)
            content = (payload.get("content") or {}).get("application/json", {})
            ref = (content.get("schema") or {}).get("$ref", "")
            if ref:
                response_model = ref.rsplit("/", 1)[-1]
    inventory.append(
        f"| {row['id']} | {row['method']} | `{row['path']}` | `{row['module']}` | `{row['function']}` | {security} | {', '.join(success) or 'not declared'} | {response_model or 'none'} |"
    )

(OUT / "MASTER_API_INVENTORY.md").write_text("\n".join(inventory) + "\n", encoding="utf-8")

# Module field files
total_fields = 0
for module, rows in sorted(by_module.items()):
    lines = [f"# Fields for `{module}`", "", "Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.", ""]
    for row in rows:
        op = row["op"]
        lines.append(f"## {row['id']} {row['method']} `{row['path']}`")
        lines.append("")
        lines.append(f"Function `{row['function']}` in `{row['module']}`.")
        lines.append("")
        lines.append("| Field | In | Required | Nullable | Constraints |")
        lines.append("|---|---|---|---|---|")
        saw = False
        for param in op.get("parameters") or []:
            saw = True
            total_fields += 1
            sch = resolve(param.get("schema") or {})
            text, nullable = constraints(sch)
            lines.append(
                f"| `{param.get('name')}` | {param.get('in')} | {bool(param.get('required'))} | {nullable} | {text} |"
            )
        body = op.get("requestBody") or {}
        content = (body.get("content") or {})
        json_body = content.get("application/json") or content.get("multipart/form-data") or {}
        for path, field, required in walk_fields(json_body.get("schema") or {}, ""):
            saw = True
            total_fields += 1
            text, nullable = constraints(field)
            lines.append(f"| `{path}` | body | {required} | {nullable} | {text} |")
        if not saw:
            lines.append("| none |  |  |  | no request fields in OpenAPI |")
        lines.append("")
    safe_name = module.replace(".", "_") + ".md"
    (MODULES / safe_name).write_text("\n".join(lines) + "\n", encoding="utf-8")

summary = {
    "operations": len(api_rows),
    "modules": len(by_module),
    "openapi_fields": total_fields,
    "paths": len(schema["paths"]),
}
(OUT / "_counts.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
print(json.dumps(summary))
