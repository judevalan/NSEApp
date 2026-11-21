"""One-off helper: add capability markers to existing test modules."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MAPPING = {
    "tests/integration/api/test_api_endpoints.py": "rest-api-endpoint",
    "tests/integration/api/test_valuation_latency_budget.py": "rest-api-endpoint",
    "tests/integration/valuation_context/test_comparative_sweep.py": "valuation-assessment",
    "tests/unit/test_config.py": "deployment-configuration",
    "tests/unit/api/test_api_coverage_gaps.py": "rest-api-endpoint",
    "tests/unit/api/test_dependencies.py": "api-dependency-injection",
    "tests/unit/api/test_deployment_boot.py": "deployment-configuration",
    "tests/unit/api/test_health.py": "health-check-endpoint",
    "tests/unit/api/test_readiness.py": "health-check-endpoint",
    "tests/unit/api/test_routes_agents.py": "rest-api-endpoint",
    "tests/unit/api/test_routes.py": "rest-api-endpoint",
    "tests/unit/api/test_stock_query_service.py": "stock-query-service",
    "tests/unit/api/test_ticker_endpoints.py": "ticker-catalog",
    "tests/unit/clients/test_yahoo_finance.py": "yahoo-finance-acl",
    "tests/unit/news_context/test_background_job.py": "news-context",
    "tests/unit/news_context/test_news_fetcher_service.py": "news-context",
    "tests/unit/news_context/domain/test_news_article.py": "news-context",
    "tests/unit/news_context/infrastructure/test_fake_repository.py": "news-context",
    "tests/unit/news_context/infrastructure/test_yahoo_finance_news_adapter.py": "news-context",
    "tests/unit/stock_context/domain/test_exchange.py": "stock-aggregate",
    "tests/unit/stock_context/domain/test_services.py": "stock-query-service",
    "tests/unit/stock_context/domain/test_stock_factory.py": "stock-factory",
    "tests/unit/stock_context/domain/test_stock_id.py": "stock-aggregate",
    "tests/unit/stock_context/domain/test_stock.py": "stock-aggregate",
    "tests/unit/stock_context/domain/test_ticker.py": "stock-aggregate",
    "tests/unit/stock_context/repository/test_repository.py": "stock-repository",
    "tests/unit/valuation_context/test_architecture.py": "valuation-strategy",
    "tests/unit/valuation_context/test_financial_metrics.py": "financial-metrics",
    "tests/unit/valuation_context/test_live_metrics_repository.py": "metrics-repository",
    "tests/unit/valuation_context/test_metrics_polling_job.py": "metrics-repository",
    "tests/unit/valuation_context/test_metrics_repository.py": "metrics-repository",
    "tests/unit/valuation_context/test_rewrite_valuation_contract.py": "valuation-strategy",
    "tests/unit/valuation_context/test_valuation_assessment.py": "valuation-assessment",
    "tests/unit/valuation_context/test_valuation_service.py": "valuation-strategy",
    "tests/unit/valuation_context/test_valuation_strategy.py": "valuation-strategy",
    "tests/unit/valuation_context/test_value_objects.py": "financial-metrics",
    "tests/unit/valuation_context/domain/test_growth.py": "growth-adjustment",
    "tests/unit/valuation_context/domain/test_intrinsic_value.py": "intrinsic-valuation",
    "tests/unit/valuation_context/domain/test_leverage_and_peg.py": "financial-metrics",
    "tests/unit/valuation_context/domain/test_market_environment.py": "market-environment",
    "tests/unit/valuation_context/domain/test_metrics.py": "financial-metrics",
    "tests/unit/valuation_context/domain/test_peer_group.py": "sector-benchmarking",
    "tests/unit/valuation_context/domain/test_sector_profile.py": "sector-benchmarking",
    "tests/unit/valuation_context/domain/test_signals.py": "valuation-strategy",
    "tests/unit/valuation_context/domain/test_weighting.py": "valuation-weighting",
    "tests/unit/valuation_context/infrastructure/test_market_environment_provider.py": "market-environment",
    "tests/unit/valuation_context/infrastructure/test_peer_group_resolver.py": "sector-benchmarking",
    "tests/unit/valuation_context/infrastructure/test_peer_industries.py": "sector-benchmarking",
    "tests/unit/valuation_context/infrastructure/test_sector_profile_registry.py": "sector-benchmarking",
}


def has_pytest_import(tree: ast.Module) -> bool:
    for node in tree.body:
        if isinstance(node, ast.Import) and any(a.name == "pytest" for a in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and node.module == "pytest":
            return True
    return False


def main() -> int:
    changed = 0
    for relative, capability in MAPPING.items():
        path = ROOT / relative
        source = path.read_text(encoding="utf-8")
        if "pytest.mark.spec(" in source:
            continue
        tree = ast.parse(source)
        last_import = 0
        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                last_import = max(last_import, node.end_lineno or 0)
        lines = source.splitlines()
        insert = []
        if not has_pytest_import(tree):
            insert.append("import pytest")
        insert.append(f'pytestmark = pytest.mark.spec("{capability}")')
        lines[last_import:last_import] = ["", *insert]
        path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
        changed += 1
    print(f"annotated {changed} modules")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
