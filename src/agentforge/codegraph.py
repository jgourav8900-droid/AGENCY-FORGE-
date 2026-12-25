"""Dependency-free Python source graph for local symbol and call navigation."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from .core import project_files

MAX_GRAPH_FILES = 1000
MAX_SYMBOLS = 10_000
MAX_SOURCE_BYTES = 2_000_000
LANGUAGE_BY_EXTENSION = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".cs": "csharp",
}
DECLARATION_TYPES = {
    "javascript": {"function_declaration", "class_declaration", "method_definition"},
    "typescript": {
        "function_declaration",
        "class_declaration",
        "method_definition",
        "interface_declaration",
        "type_alias_declaration",
        "enum_declaration",
    },
    "tsx": {
        "function_declaration",
        "class_declaration",
        "method_definition",
        "interface_declaration",
        "type_alias_declaration",
        "enum_declaration",
    },
    "go": {"function_declaration", "method_declaration", "type_spec"},
    "rust": {
        "function_item",
        "struct_item",
        "enum_item",
        "trait_item",
        "type_item",
        "const_item",
        "static_item",
    },
    "java": {
        "class_declaration",
        "interface_declaration",
        "method_declaration",
        "constructor_declaration",
        "enum_declaration",
        "record_declaration",
    },
    "csharp": {
        "class_declaration",
        "interface_declaration",
        "struct_declaration",
        "method_declaration",
        "constructor_declaration",
        "enum_declaration",
        "record_declaration",
    },
}
CALL_TYPES = {
    "call_expression",
    "method_invocation",
    "invocation_expression",
    "method_call_expression",
    "optional_call_expression",
}
IMPORT_TYPES = {"import_statement", "import_declaration", "use_declaration", "using_directive"}


def _call_name(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{_call_name(node.value)}.{node.attr}"
    try:
        return ast.unparse(node)[:200]
    except (AttributeError, ValueError):
        return type(node).__name__


class _GraphVisitor(ast.NodeVisitor):
    def __init__(self, module_id: str) -> None:
        self.module_id = module_id
        self.scope: list[str] = []
        self.current_callable = module_id
        self.symbols: list[dict[str, Any]] = []
        self.imports: list[dict[str, Any]] = []
        self.calls: list[dict[str, Any]] = []

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        qualified = ".".join([*self.scope, node.name])
        self.symbols.append(
            {
                "id": f"{self.module_id}::{qualified}",
                "name": node.name,
                "qualified_name": qualified,
                "kind": "class",
                "line": node.lineno,
                "docstring": ast.get_docstring(node) or "",
            }
        )
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        qualified = ".".join([*self.scope, node.name])
        symbol_id = f"{self.module_id}::{qualified}"
        self.symbols.append(
            {
                "id": symbol_id,
                "name": node.name,
                "qualified_name": qualified,
                "kind": "function",
                "line": node.lineno,
                "docstring": ast.get_docstring(node) or "",
            }
        )
        previous = self.current_callable
        self.current_callable = symbol_id
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()
        self.current_callable = previous

    visit_FunctionDef = _visit_function
    visit_AsyncFunctionDef = _visit_function

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self.imports.append(
                {"module": self.module_id, "imports": alias.name, "line": node.lineno}
            )

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        imported = node.module or ""
        self.imports.append({"module": self.module_id, "imports": imported, "line": node.lineno})

    def visit_Call(self, node: ast.Call) -> None:
        self.calls.append(
            {"caller": self.current_callable, "callee": _call_name(node.func), "line": node.lineno}
        )
        self.generic_visit(node)


def build_python_graph(root: str | Path, file_limit: int = MAX_GRAPH_FILES) -> dict[str, Any]:
    """Build a syntax-only Python symbol/import/call graph; no code is executed."""
    project = Path(root).resolve()
    if not project.is_dir():
        raise ValueError(f"Project directory does not exist: {project}")
    sources = [path for path in project_files(project) if path.suffix == ".py"]
    truncated = len(sources) > file_limit
    sources = sources[:file_limit]
    modules: list[str] = []
    symbols: list[dict[str, Any]] = []
    imports: list[dict[str, Any]] = []
    calls: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    skipped_files: list[dict[str, str]] = []
    for source in sources:
        module_id = source.relative_to(project).as_posix()
        modules.append(module_id)
        if source.stat().st_size > MAX_SOURCE_BYTES:
            skipped_files.append(
                {
                    "file": module_id,
                    "reason": f"Source exceeds the {MAX_SOURCE_BYTES}-byte graph limit.",
                }
            )
            continue
        try:
            tree = ast.parse(
                source.read_text(encoding="utf-8", errors="replace"), filename=module_id
            )
        except (SyntaxError, ValueError) as exc:
            errors.append(
                {"file": module_id, "line": getattr(exc, "lineno", None), "message": str(exc)}
            )
            continue
        visitor = _GraphVisitor(module_id)
        visitor.visit(tree)
        symbols.extend(visitor.symbols)
        imports.extend(visitor.imports)
        calls.extend(visitor.calls)
        if len(symbols) >= MAX_SYMBOLS:
            symbols = symbols[:MAX_SYMBOLS]
            truncated = True
            break
    candidates: dict[str, list[str]] = {}
    for symbol in symbols:
        candidates.setdefault(symbol["name"], []).append(symbol["id"])
    for edge in calls:
        name = edge["callee"].rsplit(".", 1)[-1]
        matches = candidates.get(name, [])
        edge["resolved_to"] = matches[0] if len(matches) == 1 else None
        edge["resolution"] = (
            "unique"
            if len(matches) == 1
            else ("ambiguous" if len(matches) > 1 else "external_or_dynamic")
        )
    return {
        "root": str(project),
        "language": "Python",
        "modules": modules,
        "symbols": symbols,
        "imports": imports,
        "calls": calls,
        "syntax_errors": errors,
        "skipped_files": skipped_files,
        "truncated": truncated,
        "note": "Static AST evidence only: dynamic dispatch, generated code, and runtime behavior may not appear in this graph.",
    }


def find_callers(root: str | Path, symbol: str) -> dict[str, Any]:
    if not symbol.strip():
        raise ValueError("Symbol name cannot be empty.")
    graph = build_python_graph(root)
    matches = [
        edge
        for edge in graph["calls"]
        if edge["callee"] == symbol
        or edge["callee"].endswith(f".{symbol}")
        or (edge.get("resolved_to") or "").endswith(f"::{symbol}")
    ]
    return {
        "root": graph["root"],
        "symbol": symbol,
        "callers": matches,
        "syntax_errors": graph["syntax_errors"],
        "truncated": graph["truncated"],
    }


def _source_text(source: bytes, node: Any) -> str:
    return source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")


def _tree_sitter_file(source: bytes, module_id: str, language: str, parser: Any) -> dict[str, Any]:
    tree = parser.parse(source)
    symbols: list[dict[str, Any]] = []
    imports: list[dict[str, Any]] = []
    calls: list[dict[str, Any]] = []
    declarations = DECLARATION_TYPES.get(language, set())

    def walk(node: Any, scope: list[str], caller: str) -> None:
        local_scope = scope
        local_caller = caller
        node_type = node.type
        if node_type in declarations:
            name_node = node.child_by_field_name("name")
            if name_node is None:
                name_node = next(
                    (
                        child
                        for child in node.named_children
                        if child.type in {"identifier", "type_identifier", "field_identifier"}
                    ),
                    None,
                )
            if name_node is not None:
                name = _source_text(source, name_node)
                qualified = ".".join([*scope, name])
                symbol_id = f"{module_id}::{qualified}"
                kind = (
                    "function"
                    if any(term in node_type for term in ("function", "method", "constructor"))
                    else "type"
                )
                symbols.append(
                    {
                        "id": symbol_id,
                        "name": name,
                        "qualified_name": qualified,
                        "kind": kind,
                        "language": language,
                        "line": node.start_point.row + 1,
                        "docstring": "",
                    }
                )
                local_scope = [*scope, name]
                if kind == "function":
                    local_caller = symbol_id
        if node_type in IMPORT_TYPES:
            imports.append(
                {
                    "module": module_id,
                    "imports": _source_text(source, node)[:500],
                    "line": node.start_point.row + 1,
                    "language": language,
                }
            )
        if node_type in CALL_TYPES:
            target_node = node.child_by_field_name("function") or node.child_by_field_name("name")
            if target_node is None and node.named_children:
                target_node = node.named_children[0]
            if target_node is not None:
                calls.append(
                    {
                        "caller": local_caller,
                        "callee": _source_text(source, target_node)[:200],
                        "line": node.start_point.row + 1,
                        "language": language,
                    }
                )
        for child in node.named_children:
            walk(child, local_scope, local_caller)

    walk(tree.root_node, [], module_id)
    errors = []
    if tree.root_node.has_error:
        errors.append(
            {
                "file": module_id,
                "line": None,
                "message": "Tree-sitter reported one or more syntax error nodes.",
            }
        )
    return {"symbols": symbols, "imports": imports, "calls": calls, "syntax_errors": errors}


def parse_code_file(
    project: Path, source_path: Path, parser_cache: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Parse one supported source file into graph records for incremental indexing."""
    language = LANGUAGE_BY_EXTENSION[source_path.suffix.lower()]
    module_id = source_path.relative_to(project).as_posix()
    if source_path.stat().st_size > MAX_SOURCE_BYTES:
        return {
            "language": language,
            "modules": [module_id],
            "symbols": [],
            "imports": [],
            "calls": [],
            "syntax_errors": [],
            "skipped_files": [
                {
                    "file": module_id,
                    "reason": f"Source exceeds the {MAX_SOURCE_BYTES}-byte graph limit.",
                }
            ],
            "unavailable_files": [],
        }
    source = source_path.read_bytes()
    if language == "python":
        try:
            tree = ast.parse(source.decode("utf-8", errors="replace"), filename=module_id)
        except (SyntaxError, ValueError) as exc:
            return {
                "language": language,
                "modules": [module_id],
                "symbols": [],
                "imports": [],
                "calls": [],
                "syntax_errors": [
                    {"file": module_id, "line": getattr(exc, "lineno", None), "message": str(exc)}
                ],
                "skipped_files": [],
                "unavailable_files": [],
            }
        visitor = _GraphVisitor(module_id)
        visitor.visit(tree)
        return {
            "language": language,
            "modules": [module_id],
            "symbols": visitor.symbols,
            "imports": visitor.imports,
            "calls": visitor.calls,
            "syntax_errors": [],
            "skipped_files": [],
            "unavailable_files": [],
        }
    try:
        from tree_sitter_language_pack import get_parser
    except ImportError:
        return {
            "language": language,
            "modules": [],
            "symbols": [],
            "imports": [],
            "calls": [],
            "syntax_errors": [],
            "skipped_files": [],
            "unavailable_files": [
                {
                    "file": module_id,
                    "language": language,
                    "reason": "Install the optional codegraph extra.",
                }
            ],
        }
    grammar = "typescript" if language == "tsx" else language
    parsers = parser_cache if parser_cache is not None else {}
    if grammar not in parsers:
        try:
            parsers[grammar] = get_parser(grammar)
        except Exception as exc:
            raise ValueError(
                f"Tree-sitter grammar '{grammar}' is unavailable locally. Connect to the internet "
                "and run `agentforge graph --warmup`, then retry."
            ) from exc
    details = _tree_sitter_file(source, module_id, grammar, parsers[grammar])
    return {
        "language": grammar,
        "modules": [module_id],
        **details,
        "skipped_files": [],
        "unavailable_files": [],
    }


def build_code_graph(root: str | Path, parser_download: bool = True) -> dict[str, Any]:
    """Build a multi-language syntax graph; Python works without optional packages."""
    project = Path(root).resolve()
    if not project.is_dir():
        raise ValueError(f"Project directory does not exist: {project}")
    files = [
        path for path in project_files(project) if path.suffix.lower() in LANGUAGE_BY_EXTENSION
    ]
    truncated = len(files) > MAX_GRAPH_FILES
    files = files[:MAX_GRAPH_FILES]
    graph: dict[str, Any] = {
        "root": str(project),
        "modules": [],
        "symbols": [],
        "imports": [],
        "calls": [],
        "syntax_errors": [],
        "skipped_files": [],
        "unavailable_files": [],
        "truncated": truncated,
        "languages": [],
    }
    parser_cache: dict[str, Any] = {}
    for source_path in files:
        try:
            details = parse_code_file(project, source_path, parser_cache)
        except Exception as exc:
            language = LANGUAGE_BY_EXTENSION[source_path.suffix.lower()]
            graph["unavailable_files"].append(
                {
                    "file": source_path.relative_to(project).as_posix(),
                    "language": language,
                    "reason": str(exc)[:300],
                }
            )
            continue
        graph["modules"].extend(details["modules"])
        graph["symbols"].extend(details["symbols"])
        graph["imports"].extend(details["imports"])
        graph["calls"].extend(details["calls"])
        graph["syntax_errors"].extend(details["syntax_errors"])
        graph["skipped_files"].extend(details["skipped_files"])
        graph["unavailable_files"].extend(details["unavailable_files"])
        if details["modules"] and details["language"] not in graph["languages"]:
            graph["languages"].append(details["language"])
    candidates: dict[str, list[str]] = {}
    for symbol in graph["symbols"]:
        candidates.setdefault(symbol["name"], []).append(symbol["id"])
    for edge in graph["calls"]:
        name = edge["callee"].rsplit(".", 1)[-1]
        matches = candidates.get(name, [])
        edge["resolved_to"] = matches[0] if len(matches) == 1 else None
        edge["resolution"] = (
            "unique"
            if len(matches) == 1
            else ("ambiguous" if len(matches) > 1 else "external_or_dynamic")
        )
    graph["languages"].sort()
    graph["note"] = (
        "Static syntax evidence only. Dynamic dispatch, generated code, and runtime behavior may not appear in this graph. Tree-sitter grammars may download on first use; prewarm them before offline work."
    )
    return graph


def prewarm_parsers(languages: list[str] | None = None) -> dict[str, Any]:
    """Download the optional grammars needed for offline graphing."""
    try:
        from tree_sitter_language_pack import download
    except ImportError as exc:
        raise ValueError(
            "Install the optional parser package with `pip install -e '.[codegraph]'`."
        ) from exc
    requested = languages or ["javascript", "typescript", "go", "rust", "java", "csharp"]
    download(requested)
    return {"downloaded_languages": requested}
