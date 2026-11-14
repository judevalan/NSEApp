"""Valuation Context infrastructure layer

Contains: CachingMetricsRepository, InfluxDBMetricsRepository, LiveMetricsRepository.

Live infrastructure uses the shared `src.clients.yahoo_finance.YahooFinanceClient`
(REST ACL) rather than a context-local adapter.
"""
