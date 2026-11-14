"""Static import/symbol analyzer that regenerates the NSEApp knowledge graph.

Outputs (written to the repo root):
  KNOWLEDGE-GRAPH.json  machine-readable nodes/edges
  CODEBASE-GRAPH.mmd   Mermaid file-level import graph clustered by category

Usage:
  python tools/gen_graph.py [--root .] [--check]
"""

import argparse
import ast
import collections
import json
import os
import pathlib
import re


def safe_id(value):
    return re.sub(r"[^A-Za-z0-9]", "_", value)

EXCLUDED = ("__pycache__", ".venv", ".git", "node_modules")


def parse_file(path):
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
    except (OSError, SyntaxError, ValueError):
        return {"imports": [], "classes": [], "funcs": []}

    imports, classes, funcs = [], [], []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imports.append(node.module)
            else:
                imports.extend(f"{'.' * node.level}{alias.name}" for alias in node.names)
        elif isinstance(node, ast.ClassDef):
            classes.append(node.name)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.append(node.name)
    return {"imports": imports, "classes": classes, "funcs": funcs}


def resolve(module, paths, modules):
    """Map a dotted module to a repo-relative file: exact module, then package, then unique prefix."""
    if module in modules:
        return modules[module]
    stem = module.replace(".", "/")
    for candidate in (f"{stem}.py", f"{stem}/__init__.py"):
        if candidate in paths:
            return candidate
    prefixed = sorted(p for p in paths if p.startswith(stem + "/"))
    return prefixed[0] if len(prefixed) == 1 else None


def categorize(rel):
    if "stock_context/domain" in rel:
        return "domain-stock"
    if "valuation_context/domain" in rel:
        return "domain-valuation"
    if "news_context/domain" in rel:
        return "domain-news"
    if "stock_context" in rel:
        return "stock-context"
    if "valuation_context" in rel:
        return "valuation-context"
    if "news_context" in rel:
        return "news-context"
    if "src/api" in rel:
        return "api-layer"
    if "src/clients" in rel or "src/catalog" in rel:
        return "infrastructure"
    return "core"


SEMANTIC_NODES = [
    {"id": "BC:stock-info", "label": "Stock Information Context", "type": "bounded-context", "category": "domain-stock"},
    {"id": "BC:valuation", "label": "Valuation Analysis Context", "type": "bounded-context", "category": "domain-valuation"},
    {"id": "BC:news", "label": "News Context", "type": "bounded-context", "category": "domain-news"},
    {"id": "API:FastAPI", "label": "FastAPI (main.py + src/api)", "type": "api", "category": "api-layer"},
    {"id": "SVC:StockQueryService", "label": "StockQueryService (orchestrator)", "type": "service", "category": "api-layer"},
    {"id": "EXT:YahooFinance", "label": "Yahoo Finance API", "type": "external", "category": "infrastructure"},
    {"id": "DB:MongoDB", "label": "MongoDB (stocks/news/rules)", "type": "database", "category": "infrastructure"},
    {"id": "DB:InfluxDB", "label": "InfluxDB (metrics TS)", "type": "database", "category": "infrastructure"},
    {"id": "DB:Redis", "label": "Redis (cache 60s TTL)", "type": "database", "category": "infrastructure"},
    {"id": "CAT:TickerCatalog", "label": "TickerCatalog (offline-first)", "type": "service", "category": "api-layer"},
]

SEMANTIC_EDGES = [
    {"source": "API:FastAPI", "target": "SVC:StockQueryService", "type": "delegates", "label": "Depends(get_stock_query_service)"},
    {"source": "SVC:StockQueryService", "target": "BC:stock-info", "type": "queries", "label": "find_by_ticker"},
    {"source": "SVC:StockQueryService", "target": "BC:valuation", "type": "queries", "label": "assess_stock"},
    {"source": "SVC:StockQueryService", "target": "BC:news", "type": "queries", "label": "find_by_ticker limit=5"},
    {"source": "BC:stock-info", "target": "EXT:YahooFinance", "type": "fetches", "label": "LiveStockRepository"},
    {"source": "BC:valuation", "target": "EXT:YahooFinance", "type": "fetches", "label": "LiveMetricsRepository / ACL"},
    {"source": "BC:news", "target": "EXT:YahooFinance", "type": "fetches", "label": "YahooFinanceNewsRepository"},
    {"source": "BC:stock-info", "target": "DB:MongoDB", "type": "persists", "label": "stocks collection"},
    {"source": "BC:valuation", "target": "DB:InfluxDB", "type": "persists", "label": "stock_metrics measurement"},
    {"source": "BC:valuation", "target": "DB:Redis", "type": "caches", "label": "60s TTL"},
    {"source": "BC:news", "target": "DB:MongoDB", "type": "persists", "label": "news_articles (TTL 30d)"},
    {"source": "API:FastAPI", "target": "CAT:TickerCatalog", "type": "uses", "label": "/api/tickers* offline-first"},
    {"source": "CAT:TickerCatalog", "target": "DB:MongoDB", "type": "optional-cache", "label": "never required"},
]


def collect(root):
    def walk(sub):
        if not (root / sub).exists():
            return []
        return [
            p
            for p in (root / sub).rglob("*.py")
            if not any(part in EXCLUDED for part in p.parts)
        ]

    src_files = sorted(walk("src"))
    test_files = sorted(walk("tests"))
    paths = {p.relative_to(root).as_posix() for p in src_files}
    modules = {
        rel.removesuffix(".py").replace("/", ".").removesuffix(".__init__"): rel
        for rel in paths
    }

    nodes, edges, seen_edges = [], [], set()
    for path in src_files:
        rel = path.relative_to(root).as_posix()
        info = parse_file(path)
        module = rel.removesuffix(".py").replace("/", ".").removesuffix(".__init__")
        nodes.append(            {
                "id": rel,
                "label": path.name,
                "module": module,
                "type": "file",
                "category": categorize(rel),
                "classes": info["classes"][:20],
                "functions": [f for f in info["funcs"] if not f.startswith("_")][:20],
                "path": rel,
            }
        )
        for imp in info["imports"]:
            if not imp.startswith("src"):
                continue
            target = resolve(imp, paths, modules)
            edge = (
                {"source": rel, "target": target, "type": "imports", "label": imp}
                if target
                else {"source": rel, "target": imp, "type": "imports-unresolved", "label": imp}
            )
            key = (edge["source"], edge["target"], edge["label"])
            if key not in seen_edges:
                seen_edges.add(key)
                edges.append(edge)

    nodes.extend(SEMANTIC_NODES)
    edges.extend(SEMANTIC_EDGES)
    counts = {
        "files": len(src_files),
        "test_files": len(test_files),
        "nodes": len(nodes),
        "edges": len(edges),
    }
    return {"root": str(root), "generated_by": "tools/gen_graph.py", "counts": counts, "nodes": nodes, "edges": edges}, counts


def mermaid(nodes, edges):
    def safe(value):
        return re.sub(r"[^A-Za-z0-9_]", "_", value)

    ids, buckets = {}, collections.defaultdict(list)
    for node in nodes:
        if node["type"] == "file":
            buckets[node["category"]].append(node)

    lines = ["graph TD"]
    for category in sorted(buckets):
        lines.append(f'  subgraph {safe(category)}["{category}"]')
        for node in buckets[category]:
            ids[node["id"]] = safe(node["id"])
            lines.append(f'    {ids[node["id"]]}["{node["label"]}"]')
        lines.append("  end")
    for edge in edges:
        if edge["source"] in ids and edge["target"] in ids:
            label = edge["label"].replace("src.", "").replace("_context", "")
            lines.append(f'  {ids[edge["source"]]} -->|{label}| {ids[edge["target"]]}')
    return "\n".join(lines) + "\n"


CATEGORY_TITLES = {
    "api-layer": "API Layer",
    "stock-context": "Stock Context",
    "valuation-context": "Valuation Context",
    "news-context": "News Context",
    "domain-stock": "Stock Domain",
    "domain-valuation": "Valuation Domain",
    "domain-news": "News Domain",
    "infrastructure": "Shared ACL",
    "core": "Core",
}

CATEGORY_ORDER = [
    "api-layer",
    "domain-stock",
    "stock-context",
    "domain-valuation",
    "valuation-context",
    "domain-news",
    "news-context",
    "infrastructure",
    "core",
]


def mindmap(nodes, edges):
    """Emit a Mermaid mindmap: context -> package -> file -> public symbols.

    Mermaid mindmaps are indentation-only, so the import edges are not rendered here;
    use CODEBASE-GRAPH.mmd for the edge view.
    """
    files = [n for n in nodes if n["type"] == "file"]
    semantic = [n for n in nodes if n["type"] != "file"]
    buckets = collections.defaultdict(list)
    for node in files:
        buckets[node["category"]].append(node)

    def clean(text):
        """Mermaid mindmap node text rejects (), [], {}, <>, quotes and colons."""
        collapsed = re.sub(r"\s+", " ", str(text)).strip()
        return re.sub(r"[()\[\]{}<>:;\"']", "", collapsed)

    lines = ["mindmap", "  root((NSEApp))"]

    ordered = [c for c in CATEGORY_ORDER if c in buckets] + sorted(set(buckets) - set(CATEGORY_ORDER))
    for index, category in enumerate(ordered):
        title = CATEGORY_TITLES.get(category, category)
        lines.append(f"    ctx{index}(({title}))")
        for package in sorted({os.path.dirname(n["id"]) for n in buckets[category]}):
            lines.append(f"      pkg{index}{safe_id(package)}[{clean(package or 'root')}]")
            for node in sorted((n for n in buckets[category] if os.path.dirname(n["id"]) == package), key=lambda n: n["label"]):
                lines.append(f"        f{index}{safe_id(node['id'])}[{clean(node['label'])}]")
                symbols = [s for s in (node["classes"] + node["functions"]) if s][:4]
                for position, symbol in enumerate(symbols):
                    lines.append(f"          s{index}{safe_id(node['id'])}{position}[{clean(symbol)}]")

    if semantic:
        lines.append("    ctxS((Semantic Nodes))")
        for node in semantic:
            lines.append(f"      n{safe_id(node['id'])}[{clean(node['label'])}]")

    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parent.parent))
    parser.add_argument("--check", action="store_true", help="write nothing, print counts only")
    args = parser.parse_args()

    root = pathlib.Path(args.root).resolve()
    graph, counts = collect(root)
    diagram = mermaid(graph["nodes"], graph["edges"])
    tree = mindmap(graph["nodes"], graph["edges"])

    if not args.check:
        (root / "KNOWLEDGE-GRAPH.json").write_text(json.dumps(graph, indent=2), encoding="utf-8")
        (root / "CODEBASE-GRAPH.mmd").write_text(diagram, encoding="utf-8")
        (root / "KNOWLEDGE-GRAPH-MINDMAP.mmd").write_text(tree, encoding="utf-8")

    print(f"files={counts['files']} test_files={counts['test_files']} nodes={counts['nodes']} edges={counts['edges']}")


if __name__ == "__main__":
    main()
