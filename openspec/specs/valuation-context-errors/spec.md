# valuation-context-errors Specification

## Purpose

Defines the domain exception hierarchy for the valuation context. Every failure
that originates inside valuation raises a `ValuationContextError` subclass, so
callers can catch one base type and still inspect precise failure details. The
hierarchy separates "could not fetch" (`MetricsFetchError`) from "nothing
stored" (`MetricsNotFoundError`), which the service and background job handle
differently.

## Requirements

### Requirement: ValuationContextError is the base exception for the valuation context

The valuation context MUST define `ValuationContextError` as the base class for
all of its domain exceptions, so callers can catch one type for any valuation
failure. Every other valuation exception MUST inherit from it.

#### Scenario: Specific exceptions are subclasses

- **WHEN** `MetricsFetchError` and `MetricsNotFoundError` are inspected
- **THEN** both are subclasses of `ValuationContextError`

#### Scenario: Base exception can be raised and caught

- **WHEN** code raises `ValuationContextError("failure")` and catches it as
  `ValuationContextError`
- **THEN** the caught exception's message is `"failure"`

### Requirement: MetricsFetchError carries ticker and reason attributes

`MetricsFetchError` MUST be raised when fetching metrics from an external source
fails. It MUST expose the failing `ticker` and a human-readable `reason`, and
its string form MUST name both.

#### Scenario: Fetch failure exposes ticker and reason

- **WHEN** `MetricsFetchError("SBIN", "upstream timeout")` is constructed
- **THEN** `.ticker == "SBIN"`
- **AND** `.reason == "upstream timeout"`
- **AND** `str(error)` contains `"SBIN"` and `"upstream timeout"`

#### Scenario: Fetch failure is a valuation context error

- **WHEN** a caller catches `ValuationContextError`
- **THEN** an escaping `MetricsFetchError` is caught

### Requirement: MetricsNotFoundError signals absent metrics

`MetricsNotFoundError` MUST be raised when no metrics exist for a requested
ticker. It MUST expose the `ticker` and name it in its string form.

#### Scenario: Missing metrics exposes the ticker

- **WHEN** `MetricsNotFoundError("TCS")` is constructed
- **THEN** `.ticker == "TCS"`
- **AND** `str(error)` contains `"TCS"`

#### Scenario: Service raises the error for an unknown ticker

- **WHEN** `ValuationService` is asked to assess a ticker with no stored metrics
- **THEN** it raises `MetricsNotFoundError` naming that ticker
