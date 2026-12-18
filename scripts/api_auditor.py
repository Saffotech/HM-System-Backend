"""Local static API auditor. Does not change application behavior or call write APIs.

Run from HM-System-Backend:

    .\\.venv\\Scripts\\python.exe scripts/api_auditor.py
"""

from __future__ import annotations

import ast
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DISABLE_BACKGROUND_WORKERS", "1")

OUT = ROOT / "docs" / "api-audit" / "generated"
INVENTORY = ROOT / "docs" / "api-audit" / "MASTER_API_INVENTORY.md"
SKIP_DIRS = {".venv", "venv", "__pycache__", ".git", "alembic", "uploads"}
HTTP_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}
FRAMEWORK_MODULES = {"fastapi.applications"}


def load_inventory() -> dict[tuple[str, str], str]:
    mapping = {}
    if not INVENTORY.exists():
        return mapping
    row = re.compile(r"^\|\s*(API-\d+)\s*\|\s*([A-Z]+)\s*\|\s*`([^`]+)`\s*\|")
    for line in INVENTORY.read_text(encoding="utf-8").splitlines():
        match = row.match(line)
        if match:
            mapping[(match.group(2), match.group(3))] = match.group(1)
    return mapping


def resolve_schema(node, schemas, depth=0):
    if not isinstance(node, dict) or depth > 8:
        return {}
    if "$ref" in node:
        return resolve_schema(schemas.get(node["$ref"].rsplit("/", 1)[-1], {}), schemas, depth + 1)
    if "allOf" in node:
        merged = {"properties": {}, "required": []}
        for part in node["allOf"]:
            piece = resolve_schema(part, schemas, depth + 1)
            merged["properties"].update(piece.get("properties") or {})
            merged["required"].extend(piece.get("required") or [])
        return merged
    return node


def walk_fields(node, schemas, prefix="", schema_name=""):
    if isinstance(node, dict) and "$ref" in node:
        schema_name = node["$ref"].rsplit("/", 1)[-1]
    node = resolve_schema(node, schemas)
    required = set(node.get("required") or [])
    rows = []
    properties = node.get("properties") or {}
    for name, raw in properties.items():
        field = resolve_schema(raw, schemas)
        path = f"{prefix}.{name}" if prefix else name
        nullable = any(
            isinstance(option, dict) and option.get("type") == "null"
            for option in field.get("anyOf") or []
        )
        rows.append(
            {
                "field": path,
                "type": field.get("type"),
                "format": field.get("format"),
                "required": name in required,
                "nullable": nullable,
                "default": field.get("default"),
                "min_length": field.get("minLength"),
                "max_length": field.get("maxLength"),
                "minimum": field.get("minimum"),
                "maximum": field.get("maximum"),
                "pattern": field.get("pattern"),
                "enum": field.get("enum"),
                "extra_forbidden": node.get("additionalProperties") is False,
                "schema": schema_name,
            }
        )
        if field.get("properties"):
            rows.extend(walk_fields(field, schemas, path, schema_name))
        items = field.get("items")
        if isinstance(items, dict):
            item_schema = items.get("$ref", "").rsplit("/", 1)[-1] if isinstance(items, dict) else schema_name
            item = resolve_schema(items, schemas)
            if item.get("properties"):
                rows.extend(walk_fields(items, schemas, path + "[]", item_schema or schema_name))
    return rows


def literal(node):
    if isinstance(node, ast.Constant):
        return node.value
    return None


def call_name(node: ast.AST) -> str | None:
    func = getattr(node, "func", None)
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def module_to_file(module: str) -> str | None:
    relative = module.replace(".", "/")
    for candidate in (relative + ".py", relative + "/__init__.py"):
        if (ROOT / candidate).exists():
            return candidate
    return None


def resolve_relative(file: str, level: int, module: str | None) -> str | None:
    package = file.split("/")[:-1]
    if level > len(package) + 1:
        return None
    base = package[: len(package) - (level - 1)]
    if module:
        base.extend(module.split("."))
    return module_to_file(".".join(base))


def file_bindings(tree: ast.AST, file: str) -> dict[str, tuple[str, str, str]]:
    """Map a local name to (kind, module-or-file, original name). kind is func or module."""
    bindings = {}
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            if node.level:
                target = resolve_relative(file, node.level, node.module)
                module = ""
            else:
                module = node.module or ""
                target = module_to_file(module)
            for alias in node.names:
                local = alias.asname or alias.name
                if alias.name == "*":
                    continue
                bindings[local] = ("func", target or module, alias.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                local = alias.asname or alias.name.split(".")[0]
                bindings[local] = ("module", alias.name, alias.name)
    return bindings


def scan_sources():
    raises = []
    handlers = []
    definitions = defaultdict(list)
    by_file = defaultdict(dict)

    class Visitor(ast.NodeVisitor):
        def __init__(self, relative, bindings):
            self.relative = relative
            self.bindings = bindings
            self.function = ""
            self.class_name = ""
            self.qualname = ""

        def visit_ClassDef(self, node):
            previous = self.class_name
            self.class_name = node.name
            self.generic_visit(node)
            self.class_name = previous

        def visit_FunctionDef(self, node):
            self._function(node)

        def visit_AsyncFunctionDef(self, node):
            self._function(node)

        def _function(self, node):
            qualname = f"{self.class_name}.{node.name}" if self.class_name else node.name
            calls = structured_calls(node, self.bindings, self.relative, self.class_name)
            record = {"file": self.relative, "line": node.lineno, "qualname": qualname, "calls": calls}
            definitions[node.name].append(record)
            by_file[self.relative][qualname] = record
            previous = self.function
            previous_qual = self.qualname
            self.function = node.name
            self.qualname = qualname
            self.generic_visit(node)
            self.function = previous
            self.qualname = previous_qual

        def visit_Raise(self, node):
            if isinstance(node.exc, ast.Call):
                name = call_name(node.exc)
                if name in {"HTTPException", "APIError", "ValueError"}:
                    keywords = {kw.arg: kw.value for kw in node.exc.keywords}
                    status = literal(keywords.get("status_code"))
                    detail_node = keywords.get("detail")
                    if detail_node is None and node.exc.args:
                        detail_node = node.exc.args[0]
                    detail = literal(detail_node) if detail_node is not None else None
                    unsafe = isinstance(detail_node, ast.Call) and call_name(detail_node) in {"str", "repr"}
                    raises.append(
                        {
                            "kind": name,
                            "function": self.function,
                            "file": self.relative,
                            "line": node.lineno,
                            "status": status,
                            "detail": detail if isinstance(detail, str) else None,
                            "dynamic_detail": detail is None and detail_node is not None,
                            "exception_string": unsafe,
                        }
                    )
            self.generic_visit(node)

        def visit_ExceptHandler(self, node):
            name = ""
            if isinstance(node.type, ast.Name):
                name = node.type.id
            elif isinstance(node.type, ast.Attribute):
                name = node.type.attr
            if name:
                handlers.append({"exception": name, "file": self.relative, "function": self.function, "line": node.lineno})
            self.generic_visit(node)

    for path in ROOT.rglob("*.py"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeError):
            continue
        relative = str(path.relative_to(ROOT)).replace("\\", "/")
        tree = ast.parse(path.read_text(encoding="utf-8"))
        Visitor(relative, file_bindings(tree, relative)).visit(tree)
    return raises, definitions, handlers, by_file


def structured_calls(function: ast.AST, bindings: dict, file: str, class_name: str) -> list[dict]:
    found = []
    skip = {"HTTPException", "APIError", "Depends", "Query", "Path", "File", "Form", "Header"}
    for node in ast.walk(function):
        if isinstance(node, ast.Call) and call_name(node) == "Depends" and node.args:
            target = node.args[0]
            if isinstance(target, ast.Name):
                found.append(resolve_name(target.id, bindings, file, class_name))
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name):
            if func.id not in skip:
                found.append(resolve_name(func.id, bindings, file, class_name))
        elif isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            owner = func.value.id
            if owner == "self":
                found.append(resolve_name(f"{class_name}.{func.attr}" if class_name else func.attr, bindings, file, class_name))
            elif owner in bindings and bindings[owner][0] == "module":
                module_file = module_to_file(bindings[owner][1])
                found.append({"raw": f"{owner}.{func.attr}", "file": module_file, "function": func.attr, "status": "resolved" if module_file else "unresolved"})
            elif owner in bindings and bindings[owner][0] == "func":
                target, original = bindings[owner][1], bindings[owner][2]
                package = ""
                if target and target.endswith("/__init__.py"):
                    package = target[: -len("/__init__.py")].replace("/", ".")
                elif target and not target.endswith(".py"):
                    package = target
                nested = module_to_file(f"{package}.{original}") if package else None
                found.append(
                    {
                        "raw": f"{owner}.{func.attr}",
                        "file": nested,
                        "function": func.attr,
                        "status": "resolved" if nested else "unresolved",
                    }
                )
    return found


def resolve_name(name: str, bindings: dict, file: str, class_name: str) -> dict:
    if name in bindings and bindings[name][0] == "func":
        kind, target, original = bindings[name]
        target_file = target if target and target.endswith(".py") else module_to_file(target) if target else None
        return {"raw": name, "file": target_file, "function": original, "status": "resolved" if target_file else "unresolved"}
    return {"raw": name, "file": file, "function": name, "status": "same-file"}


def field_scenarios(field: dict) -> list[str]:
    rules = []
    if field["required"]:
        rules.append("VR-MISSING")
    if field["nullable"]:
        rules.append("VR-NULL-DECLARED")
    if field["type"] == "string":
        rules.extend(["VR-EMPTY", "VR-WHITESPACE"])
        if field["min_length"] is not None:
            rules.append("VR-BELOW-MIN-LENGTH")
        if field["max_length"] is not None:
            rules.append("VR-ABOVE-MAX-LENGTH")
    if field["type"] in {"integer", "number"}:
        rules.append("VR-WRONG-TYPE")
        if field["minimum"] is not None:
            rules.append("VR-BELOW-MIN")
        if field["maximum"] is not None:
            rules.append("VR-ABOVE-MAX")
    if field["format"]:
        rules.append("VR-FORMAT")
    if field["enum"]:
        rules.append("VR-ENUM")
    if field["extra_forbidden"]:
        rules.append("VR-UNKNOWN-FIELD")
    return rules


def potential_issues(fields: list[dict], calls: list[dict]) -> list[dict]:
    issues = []
    for field in fields:
        if field["type"] == "string" and field["max_length"] is None and not field["enum"] and field.get("in") == "body":
            issues.append(
                {
                    "kind": "string_without_max_length",
                    "field": field["field"],
                    "schema": field.get("schema") or "",
                    "severity": "low",
                    "note": "OpenAPI does not declare maxLength. Confirm the Pydantic field before treating this as a defect.",
                }
            )
        if field["type"] in {"integer", "number"} and field["minimum"] is None and field["maximum"] is None and field.get("in") == "body":
            issues.append(
                {
                    "kind": "number_without_bounds",
                    "field": field["field"],
                    "schema": field.get("schema") or "",
                    "severity": "low",
                    "note": "No numeric minimum or maximum in OpenAPI.",
                }
            )
    names = {item.get("function") or item.get("raw") for item in calls}
    if names & {"upload_photo", "upload_profile_image", "upload_profile_image"}:
        issues.append(
            {
                "kind": "upload_handler_present",
                "field": "",
                "schema": "",
                "severity": "medium",
                "note": "An upload helper is called. Confirm whether validation checks content bytes or only the extension.",
            }
        )
    return issues


def test_index() -> dict[str, list[str]]:
    found = defaultdict(list)
    tests = ROOT / "tests"
    if not tests.exists():
        return found
    for path in tests.glob("test_*.py"):
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in re.findall(r"def (test_[A-Za-z0-9_]+)", text):
            found[path.name].append(match)
    return found


def main() -> None:
    from main import app

    inventory = load_inventory()
    schema = app.openapi()
    components = schema.get("components", {}).get("schemas", {})
    operations = {}
    for path, item in schema.get("paths", {}).items():
        for method, op in item.items():
            if method in {"get", "post", "put", "patch", "delete"}:
                operations[(method.upper(), path)] = op

    raises, definitions, handlers, by_file = scan_sources()
    tests = test_index()
    test_names = " ".join(name for names in tests.values() for name in names)

    apis = []
    unresolved = []
    issue_rows = []
    field_count = 0
    manual = []

    for route in app.routes:
        methods = sorted(m for m in (getattr(route, "methods", None) or []) if m in HTTP_METHODS)
        endpoint = getattr(route, "endpoint", None)
        module = getattr(endpoint, "__module__", "") or ""
        function = getattr(endpoint, "__name__", "") or ""
        for method in methods:
            path = getattr(route, "path", "")
            api_id = inventory.get((method, path), "UNMAPPED")
            if module in FRAMEWORK_MODULES:
                continue
            op = operations.get((method, path), {})
            fields = []
            for param in op.get("parameters") or []:
                sch = resolve_schema(param.get("schema") or {}, components)
                fields.append(
                    {
                        "field": param.get("name"),
                        "in": param.get("in"),
                        "type": sch.get("type"),
                        "format": sch.get("format"),
                        "required": bool(param.get("required")),
                        "nullable": False,
                        "default": sch.get("default"),
                        "min_length": sch.get("minLength"),
                        "max_length": sch.get("maxLength"),
                        "minimum": sch.get("minimum"),
                        "maximum": sch.get("maximum"),
                        "pattern": sch.get("pattern"),
                        "enum": sch.get("enum"),
                        "extra_forbidden": False,
                    }
                )
            body = op.get("requestBody") or {}
            content = body.get("content") or {}
            json_body = content.get("application/json") or content.get("multipart/form-data") or {}
            for field in walk_fields(json_body.get("schema") or {}, components):
                field["in"] = "body"
                fields.append(field)
            field_count += len(fields)

            defs = definitions.get(function, [])
            module_file = module.split(".")[-1] + ".py"
            chosen = next((item for item in defs if item["file"].endswith(module_file)), defs[0] if len(defs) == 1 else None)
            calls = chosen["calls"] if chosen else []
            unresolved_calls = []
            resolved_callees = []
            for item in calls:
                matches = []
                if item.get("file"):
                    matches = [
                        rec
                        for rec in by_file.get(item["file"], {}).values()
                        if rec["qualname"] == item["function"]
                    ]
                if len(matches) == 0 and (item["status"] == "same-file" or not definitions.get(item["function"])):
                    continue
                if len(matches) == 1:
                    resolved_callees.append(matches[0]["qualname"].rsplit(".", 1)[-1])
                else:
                    unresolved_calls.append(item["raw"])
                    unresolved.append(
                        {
                            "api_id": api_id,
                            "function": function,
                            "call": item["raw"],
                            "file": item.get("file"),
                            "candidates": len(matches),
                        }
                    )

            followed = {function, *resolved_callees}
            related_raises = [item for item in raises if item["function"] in followed]
            issues = potential_issues(fields, calls)
            source_file = chosen["file"] if chosen else ""
            for issue in issues:
                issue_rows.append({"api_id": api_id, "method": method, "path": path, **issue})

            success = [
                code
                for code in (op.get("responses") or {})
                if str(code).startswith("2")
            ]
            if not any((op.get("responses") or {}).get(code, {}).get("content") for code in success):
                issue_rows.append(
                    {
                        "api_id": api_id,
                        "method": method,
                        "path": path,
                        "kind": "missing_success_content_schema",
                        "field": "",
                        "schema": "",
                        "severity": "low",
                        "note": "OpenAPI success response has no content schema.",
                    }
                )
            needs_manual = bool(unresolved_calls) or any(item["dynamic_detail"] for item in related_raises)
            if needs_manual:
                manual.append(api_id)

            mentioned = function in test_names or path in test_names
            apis.append(
                {
                    "api_id": api_id,
                    "method": method,
                    "path": path,
                    "module": module,
                    "function": function,
                    "source_file": source_file,
                    "security_declared": bool(op.get("security")),
                    "success_statuses": success,
                    "field_count": len(fields),
                    "fields": [
                        {**field, "scenarios": field_scenarios(field), "custom_runtime": "REQUIRES_VERIFICATION"}
                        for field in fields
                    ],
                    "static_exceptions": related_raises,
                    "unresolved_calls": unresolved_calls,
                    "shared_auth_rules": ["AUTH-MISSING", "AUTH-BAD", "AUTH-PERM"] if op.get("security") else [],
                    "verification": "STATIC_ANALYSIS",
                    "test_mentioned": mentioned,
                    "candidate_tests_are_not_executed": True,
                }
            )

    apis.sort(key=lambda row: row["api_id"])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "api_inventory.json").write_text(json.dumps(apis, indent=2), encoding="utf-8")
    (OUT / "exceptions.json").write_text(json.dumps(raises, indent=2), encoding="utf-8")
    (OUT / "exception_handlers.json").write_text(json.dumps(handlers, indent=2), encoding="utf-8")
    for item in raises:
        if item["exception_string"]:
            issue_rows.append(
                {
                    "api_id": "",
                    "method": "",
                    "path": "",
                    "kind": "exception_string_in_response",
                    "field": f"{item['file']}:{item['line']}",
                    "schema": "",
                    "severity": "high",
                    "note": "HTTPException or APIError detail is str() or repr().",
                }
            )
    (OUT / "potential_issues.json").write_text(json.dumps(issue_rows, indent=2), encoding="utf-8")
    (OUT / "unresolved_calls.json").write_text(json.dumps(unresolved, indent=2), encoding="utf-8")
    (OUT / "tests_index.json").write_text(json.dumps(tests, indent=2), encoding="utf-8")

    grouped = {}
    for row in issue_rows:
        key = (row["kind"], row.get("schema") or "", row.get("field") or "")
        bucket = grouped.setdefault(
            key,
            {
                "kind": row["kind"],
                "schema": row.get("schema") or "",
                "field": row.get("field") or "",
                "priority": row.get("severity") or "low",
                "confidence": "confirmed-pattern" if row["kind"] == "exception_string_in_response" else "heuristic",
                "reason": row["note"],
                "verification": "Read the cited schema or raise site. Do not treat a missing maxLength as a vulnerability by itself.",
                "apis": [],
            },
        )
        if row.get("api_id") and row["api_id"] not in bucket["apis"]:
            bucket["apis"].append(row["api_id"])
    deduped = sorted(grouped.values(), key=lambda item: (item["priority"], item["kind"], item["schema"], item["field"]))
    for item in deduped:
        item["apis"].sort()
    (OUT / "DEDUPLICATED_ISSUES.json").write_text(json.dumps(deduped, indent=2), encoding="utf-8")
    review_lines = [
        "# Prioritized static findings",
        "",
        "Fewer rows means duplicate API hits were grouped. It does not mean the backend is safer.",
        "",
        "| Priority | Kind | Schema or location | Affected APIs | Confidence |",
        "|---|---|---|---|---|",
    ]
    for item in deduped:
        where = item["schema"] or item["field"] or item["kind"]
        review_lines.append(
            f"| {item['priority']} | {item['kind']} | `{where}` {item['field']} | {len(item['apis'])} | {item['confidence']} |"
        )
    review_lines.extend(
        [
            "",
            "## Categories",
            "",
            f"- Confirmed static patterns: {sum(1 for item in deduped if item['confidence'] == 'confirmed-pattern')}",
            f"- Heuristic issues: {sum(1 for item in deduped if item['confidence'] == 'heuristic')}",
            f"- Unresolved call sites: {len(unresolved)}",
            f"- APIs with at least one unresolved project call: {len({row['api_id'] for row in unresolved})}",
            f"- APIs with no test-name mention: {sum(1 for row in apis if not row['test_mentioned'])}",
            "",
            "Dynamic error messages and business branches stay in each API's `static_exceptions` list inside `api_inventory.json`. They are not confirmed defects.",
        ]
    )
    (OUT / "PRIORITIZED_FINDINGS.md").write_text("\n".join(review_lines) + "\n", encoding="utf-8")

    summary = {
        "application_apis": len(apis),
        "fields": field_count,
        "exceptions": len(raises),
        "caught_exception_handlers": len(handlers),
        "potential_issue_rows_before_grouping": len(issue_rows),
        "unique_root_causes": len(deduped),
        "unresolved_call_paths": len(unresolved),
        "apis_with_unresolved_calls": len({row["api_id"] for row in unresolved}),
        "apis_flagged_for_manual_review": len({row["api_id"] for row in unresolved}),
        "unmapped_ids": sum(1 for row in apis if row["api_id"] == "UNMAPPED"),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    lines = [
        "# Automated API audit summary",
        "",
        "Static analysis only. Business rules and runtime behavior are not verified.",
        "",
        "| Metric | Count |",
        "|---|---|",
    ]
    for key, value in summary.items():
        lines.append(f"| {key} | {value} |")
    lines.extend(
        [
            "",
            "Per-API field scenarios and static exceptions are in `api_inventory.json`.",
            "Shared validation and auth rules stay in `docs/api-audit/SHARED_VALIDATION_RULES.md` and `SHARED_EXCEPTION_CONTRACTS.md`.",
            "Potential issues are heuristics. They are not confirmed defects.",
            "",
            "The 12 manually traced operations remain in `docs/api-audit/batches/API-0001-0012.md`.",
        ]
    )
    (OUT / "SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
