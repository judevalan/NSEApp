# NSEApp Valuation Strategy Pattern - Detailed Refinement
## Phase 3.1 Deep-Dive: Implementation Guidance

**Document**: spec.md & plan.md Refinement  
**Scope**: Valuation Analysis Context – Strategy Pattern Details  
**Version**: spec-v0.1.1-refinement (May 3, 2026)

---

## 1. Valuation Strategy Architecture

### 1.1 Strategy Interface (Core Abstraction)

```python
# Domain model interface (language-agnostic)
class ValuationStrategy:
    """
    Abstraction for computing stock valuation assessments.
    
    Enables:
    - Multiple strategies per stock type
    - Independent evolution (Phase 1: banking vs. tech strategies)
    - A/B testing of strategies (Phase 1: feature flags)
    - AI learning of optimal thresholds (Phase 2: learned strategies)
    """
    
    def assess(self, metrics: FinancialMetrics, stock_context: Stock) -> ValuationAssessment:
        """
        Assess stock valuation based on financial metrics.
        
        Args:
            metrics: Current financial metrics (P/E, P/B, P/CF, debt, EPS)
            stock_context: Stock metadata (sector, market cap, stock_type)
        
        Returns:
            ValuationAssessment with score, reasoning, confidence
        
        Raises:
            InvalidMetricsError: If metrics have data quality issues
        """
        pass
```

### 1.2 Normal Valuation Strategy (MVP Implementation)

**Purpose**: Generic valuation for all stock types in Phase 0.

**Thresholds** (Code-based, no database configuration):
```python
class NormalValuationStrategy(ValuationStrategy):
    """
    MVP valuation strategy: simple AND logic across metrics.
    
    Thresholds (fixed for Phase 0):
    - P/E Ratio: < 15 (undervalued), < 20 (growth acceptable), > 25 (overvalued)
    - P/B Ratio: < 1.0 (undervalued), < 1.5 (acceptable), > 2.0 (overvalued)
    - Price-to-Cash Flow: < 10 (attractive), < 5 (highly undervalued), > 15 (expensive)
    - Debt: Low (< 5B INR) preferred; high (> 20B) penalizes score
    - EPS: Positive preferred; negative (losses) reduces confidence
    """
    
    # Phase 0: Fixed thresholds (code-based)
    PE_UNDERVALUED = 15
    PE_OVERVALUED = 25
    
    PB_UNDERVALUED = 1.0
    PB_OVERVALUED = 2.0
    
    PCF_UNDERVALUED = 10
    PCF_OVERVALUED = 15
    
    DEBT_LOW_THRESHOLD_INR = 5_000_000_000     # 5B INR
    DEBT_HIGH_THRESHOLD_INR = 20_000_000_000   # 20B INR
    
    # Data quality checks
    MAX_REASONABLE_PE = 500  # Outlier detection
    MAX_REASONABLE_PB = 100
    MAX_REASONABLE_PCF = 100
```

**Assessment Logic** (AND-based):

```python
def assess(self, metrics: FinancialMetrics, stock: Stock) -> ValuationAssessment:
    """
    Assess valuation using AND logic: all metrics must align for strong signals.
    
    Scoring breakdown:
    1. Compute alignment score for each metric (0-100)
    2. Apply AND logic: undervalued if P/E < 15 AND P/B < 1 AND P/CF < 10
    3. Fallback: if 2+ metrics pass → fairly valued
    4. Average alignment scores → confidence percentage
    5. Final confidence *= 0.95 (5% uncertainty buffer)
    """
    
    # Validate metrics (handle edge cases)
    self._validate_metrics(metrics)
    
    # Compute alignment score for each metric
    pe_alignment = self._compute_pe_alignment(metrics.pe_ratio)
    pb_alignment = self._compute_pb_alignment(metrics.pb_ratio)
    pcf_alignment = self._compute_pcf_alignment(metrics.price_cf)
    debt_alignment = self._compute_debt_alignment(metrics.debt)
    
    # Count "passing" metrics (alignment > 50)
    passing_metrics = sum([
        pe_alignment > 50,
        pb_alignment > 50,
        pcf_alignment > 50,
        debt_alignment > 50
    ])
    
    # Apply AND logic for final score
    if passing_metrics == 4:
        score = ValuationScore.UNDERVALUED
    elif passing_metrics >= 2:
        score = ValuationScore.FAIRLY_VALUED
    else:
        score = ValuationScore.OVERVALUED
    
    # Compute confidence: average of metric alignments
    confidence_raw = (pe_alignment + pb_alignment + pcf_alignment + debt_alignment) / 4
    confidence_final = int(confidence_raw * 0.95)  # 5% data freshness buffer
    
    # Generate human-readable reasoning
    reason = self._generate_reasoning(metrics, pe_alignment, pb_alignment, pcf_alignment, debt_alignment)
    
    return ValuationAssessment(
        score=score,
        reason=reason,
        confidence=confidence_final
    )
```

---

## 2. Alignment Score Computation (0-100 Scale)

### 2.1 P/E Ratio Alignment

```python
def _compute_pe_alignment(self, pe_ratio: PERatio) -> float:
    """
    P/E alignment: how close is the actual P/E to optimal range?
    
    Score breakdown:
    - 100: P/E <= 15 (excellent, undervalued)
    - 75: P/E 15-20 (good, fairly valued but still attractive)
    - 50: P/E 20-25 (fair, borderline)
    - 25: P/E 25-30 (poor, overvalued)
    - 0: P/E > 30 (bad, very expensive)
    
    Edge cases:
    - P/E < 0 (negative earnings): Skip P/E check, return 0 (can't assess)
    - P/E = 0 (zero earnings): Skip P/E check, return 0
    - P/E > 500: Outlier, return 0 (data quality issue)
    """
    
    value = pe_ratio.value
    
    # Edge case: negative or zero earnings
    if value <= 0:
        return 0  # Can't assess undervaluation if losing money
    
    # Edge case: outlier detection
    if value > self.MAX_REASONABLE_PE:
        return 0  # Data quality issue
    
    # Standard scoring
    if value <= 15:
        return 100  # Excellent
    elif value <= 20:
        return 75   # Good
    elif value <= 25:
        return 50   # Fair
    elif value <= 30:
        return 25   # Poor
    else:
        return 0    # Bad
```

### 2.2 P/B Ratio Alignment

```python
def _compute_pb_alignment(self, pb_ratio: PBRatio) -> float:
    """
    P/B alignment: price-to-book ratio.
    
    Score breakdown:
    - 100: P/B <= 1.0 (excellent, trading at or below book value)
    - 75: P/B 1.0-1.5 (good, slight premium acceptable)
    - 50: P/B 1.5-2.0 (fair, moderate premium)
    - 25: P/B 2.0-3.0 (poor, steep premium)
    - 0: P/B > 3.0 (bad, very expensive)
    
    Edge cases:
    - P/B < 0: Invalid, return 0
    - P/B > 100: Outlier, return 0
    """
    
    value = pb_ratio.value
    
    if value < 0 or value > self.MAX_REASONABLE_PB:
        return 0
    
    if value <= 1.0:
        return 100
    elif value <= 1.5:
        return 75
    elif value <= 2.0:
        return 50
    elif value <= 3.0:
        return 25
    else:
        return 0
```

### 2.3 Price-to-Cash Flow Alignment

```python
def _compute_pcf_alignment(self, pcf: PriceToCashFlow) -> float:
    """
    P/CF alignment: price relative to operating cash flow.
    
    Score breakdown:
    - 100: P/CF <= 5 (excellent, highly undervalued)
    - 75: P/CF 5-10 (good, undervalued)
    - 50: P/CF 10-15 (fair, fairly valued)
    - 25: P/CF 15-20 (poor, overvalued)
    - 0: P/CF > 20 (bad, very expensive)
    
    Rationale: Cash flow is harder to manipulate than earnings, so stricter thresholds.
    
    Edge cases:
    - P/CF < 0: Negative cash flow, return 0
    - P/CF > 100: Outlier, return 0
    """
    
    value = pcf.value
    
    if value < 0 or value > self.MAX_REASONABLE_PCF:
        return 0
    
    if value <= 5:
        return 100
    elif value <= 10:
        return 75
    elif value <= 15:
        return 50
    elif value <= 20:
        return 25
    else:
        return 0
```

### 2.4 Debt Alignment

```python
def _compute_debt_alignment(self, debt: MoneyAmount) -> float:
    """
    Debt alignment: how leveraged is the company?
    
    Score breakdown:
    - 100: Debt < 5B INR (excellent, low leverage)
    - 75: Debt 5-10B INR (good, manageable)
    - 50: Debt 10-20B INR (fair, elevated)
    - 25: Debt 20-30B INR (poor, high leverage)
    - 0: Debt > 30B INR (bad, very high risk)
    
    Rationale: Debt increases financial risk; penalizes overvalued assessment.
    
    Edge case:
    - Debt < 0: Invalid data, return 0
    """
    
    value = debt.amount_inr
    
    if value < 0:
        return 0  # Invalid data
    
    if value < self.DEBT_LOW_THRESHOLD_INR:
        return 100
    elif value < 10_000_000_000:
        return 75
    elif value < 20_000_000_000:
        return 50
    elif value < 30_000_000_000:
        return 25
    else:
        return 0
```

---

## 3. Special Cases & Edge Cases

### 3.1 Negative EPS (Company is Losing Money)

**Problem**: Can't compute P/E ratio for loss-making companies; skew assessment.

**Decision**: Skip P/E check; reduce confidence.

**Implementation**:
```python
def _validate_metrics(self, metrics: FinancialMetrics) -> None:
    """Validate metric sanity; flag issues for logging."""
    if metrics.eps.amount_inr <= 0:
        self.logger.warning(
            f"Stock {metrics.ticker}: Negative EPS {metrics.eps}, "
            "skipping P/E alignment check"
        )
        self.eps_is_negative = True
    else:
        self.eps_is_negative = False

# In assess():
if self.eps_is_negative:
    pe_alignment = 0  # Skip P/E
    # Adjust final confidence down by 10% (fewer valid metrics)
    confidence_final *= 0.9
```

### 3.2 Zero P/E Ratio (Zero Earnings)

**Problem**: P/E undefined if EPS = 0.

**Decision**: Treat as missing data; skip P/E check.

**Implementation**: Same as negative EPS handling.

---

### 3.3 New IPO (< 6 Months Trading History)

**Problem**: Limited historical data; metrics may be unreliable.

**Decision**: Reduce confidence if stock is new IPO.

**Implementation** (Phase 1):
```python
def assess(self, metrics: FinancialMetrics, stock: Stock) -> ValuationAssessment:
    # ... compute alignments ...
    
    # Adjust confidence for IPO risk
    if stock.days_since_ipo < 180:  # < 6 months
        confidence_final *= 0.8  # Reduce by 20%
        reason += f"\n[Warning: IPO within {stock.days_since_ipo} days; lower confidence]"
    
    return ValuationAssessment(score, reason, confidence_final)
```

### 3.4 Extreme Debt (Debt > 2x Market Cap)

**Problem**: Financial distress signal; may indicate bankruptcy risk.

**Decision**: Automatic OVERVALUED regardless of other metrics.

**Implementation** (Phase 1):
```python
if debt.amount_inr > (stock.market_cap * 2):
    return ValuationAssessment(
        score=ValuationScore.OVERVALUED,
        reason=f"Debt {debt} exceeds 2x market cap {stock.market_cap}; financial distress risk",
        confidence=95  # High confidence in negative assessment
    )
```

### 3.5 Delisted Stock

**Problem**: Company no longer traded; metrics irrelevant.

**Decision**: Return 404 at repository level (before strategy).

**Implementation**: Handled in `StockRepository.find_by_ticker()` → returns None if stock is delisted.

---

## 4. Reasoning Generation (Human-Readable Explanation)

### 4.1 Reasoning Template

```python
def _generate_reasoning(
    self, 
    metrics: FinancialMetrics,
    pe_align: float,
    pb_align: float,
    pcf_align: float,
    debt_align: float
) -> str:
    """
    Generate explanation of assessment in investor-friendly language.
    
    Example outputs:
    - "P/E 12 (< 15, excellent) + P/B 0.8 (< 1, excellent) + P/CF 6 (< 10, excellent) + Debt low (excellent) = UNDERVALUED"
    - "P/E 18 (good) + P/B 1.3 (good) + P/CF 12 (fair) + Debt moderate = FAIRLY_VALUED (2/4 metrics pass)"
    - "P/E 40 (bad) + P/B 3.0 (bad) + P/CF 18 (bad) + Debt high (bad) = OVERVALUED"
    """
    
    # Map alignment score to descriptor
    def score_to_descriptor(score: float) -> str:
        if score >= 90:
            return "excellent"
        elif score >= 70:
            return "good"
        elif score >= 50:
            return "fair"
        elif score >= 25:
            return "poor"
        else:
            return "bad"
    
    # Build reasoning string
    parts = []
    
    if metrics.eps > 0:
        parts.append(
            f"P/E {metrics.pe_ratio.value} "
            f"({score_to_descriptor(pe_align)})"
        )
    else:
        parts.append("P/E [skip: negative earnings]")
    
    parts.append(
        f"P/B {metrics.pb_ratio.value} "
        f"({score_to_descriptor(pb_align)})"
    )
    
    parts.append(
        f"P/CF {metrics.price_cf.value} "
        f"({score_to_descriptor(pcf_align)})"
    )
    
    debt_desc = "low" if metrics.debt < 5e9 else "moderate" if metrics.debt < 20e9 else "high"
    parts.append(f"Debt {debt_desc} ({score_to_descriptor(debt_align)})")
    
    reason = " + ".join(parts)
    reason += f" = {self.score.name}"
    
    return reason
```

---

## 5. Strategy Factory (Prepare for Phase 1 Extensibility)

### 5.1 Strategy Selection

**Phase 0**: Only `NormalValuationStrategy`.  
**Phase 1**: Extend with sector-specific strategies.

**Factory Interface** (prepared for Phase 1):

```python
class ValuationStrategyFactory:
    """
    Factory for creating appropriate valuation strategy.
    
    Phase 0: Returns NormalValuationStrategy for all stocks
    Phase 1: Returns sector-specific strategies (BankingStockStrategy, TechStrategy)
    """
    
    @staticmethod
    def create_strategy(stock: Stock, config: StrategyConfig) -> ValuationStrategy:
        """
        Select strategy based on stock sector and configuration.
        
        Args:
            stock: Stock aggregate with metadata (sector, market_cap)
            config: Strategy configuration (feature flags, A/B test group)
        
        Returns:
            Appropriate ValuationStrategy instance
        """
        
        # Phase 0: Always use NormalValuationStrategy
        return NormalValuationStrategy()
        
        # Phase 1: Extend to sector-specific
        # if stock.sector == "Finance":
        #     return BankingStockValuationStrategy()
        # elif stock.sector == "Technology":
        #     return TechStockValuationStrategy()
        # else:
        #     return NormalValuationStrategy()
```

---

## 6. Phase 1+ Evolution Path

### 6.1 BankingStockValuationStrategy (Phase 1)

**Why different?** Banks have different financial characteristics:
- Higher P/B ratios normal due to intangible assets
- Different ROE expectations
- Regulatory capital requirements affect leverage

**Threshold changes** (Phase 1):
```python
class BankingStockValuationStrategy(ValuationStrategy):
    # Relax P/B threshold for banks
    PB_UNDERVALUED = 1.5  # vs. 1.0 in Normal
    PB_OVERVALUED = 3.0   # vs. 2.0 in Normal
    
    # Banks with moderate debt acceptable (regulatory requirement)
    DEBT_HIGH_THRESHOLD_INR = 50_000_000_000  # 50B (vs. 20B in Normal)
```

### 6.2 Configurable Rules via Feature Flags (Phase 1)

**Purpose**: A/B test different threshold sets without redeploying.

```python
# Phase 1: Add feature flag support
def create_strategy(stock: Stock, config: StrategyConfig) -> ValuationStrategy:
    # Check if A/B test is active
    if config.feature_flag_manager.is_enabled("aggressive_valuation_test", user_id):
        # More lenient thresholds (attract more users)
        return NormalValuationStrategy(
            pe_threshold=20,  # vs. 15
            pb_threshold=1.5, # vs. 1.0
            pcf_threshold=15  # vs. 10
        )
    else:
        # Default conservative thresholds
        return NormalValuationStrategy()
```

### 6.3 AI-Learned Thresholds (Phase 2)

**Purpose**: Machine learning finds optimal thresholds based on investor outcomes.

```python
# Phase 2: Event sourcing provides historical decision data
# ML model trains on: (metrics) → (investor chose this stock) → (outcome: gain/loss)
# Learns: optimal thresholds per sector, market conditions

class LearnedValuationStrategy(ValuationStrategy):
    """
    AI-learned strategy based on historical investor decisions.
    Thresholds optimized for user profit outcomes.
    """
    
    def __init__(self, model: MachineLearningModel):
        self.model = model  # Pre-trained ML model
    
    def assess(self, metrics: FinancialMetrics, stock: Stock) -> ValuationAssessment:
        # Use ML model to predict optimal thresholds
        predicted_thresholds = self.model.predict_thresholds(
            sector=stock.sector,
            market_cap=stock.market_cap,
            current_conditions=self.market_conditions
        )
        
        # Compute alignment against learned thresholds
        # ... rest of assessment ...
```

---

## 7. Testing Implications

### 7.1 Unit Tests (TDD)

```python
# tests/unit/contexts/valuation_analysis/test_normal_valuation_strategy.py

def test_pe_alignment_excellent():
    """P/E 12 vs threshold 15 → 100 alignment."""
    strategy = NormalValuationStrategy()
    assert strategy._compute_pe_alignment(PERatio(12.0)) == 100

def test_pe_alignment_negative_earnings():
    """Negative EPS → 0 alignment (can't assess)."""
    assert strategy._compute_pe_alignment(PERatio(-5.0)) == 0

def test_assessment_all_metrics_pass():
    """All metrics excellent → UNDERVALUED, confidence >= 90."""
    metrics = FinancialMetrics(
        pe_ratio=PERatio(12.0),
        pb_ratio=PBRatio(0.8),
        price_cf=PriceToCashFlow(6.0),
        debt=MoneyAmount(100_000_000),
        eps=MoneyAmount(50.0)
    )
    assessment = strategy.assess(metrics, mock_stock)
    assert assessment.score == ValuationScore.UNDERVALUED
    assert assessment.confidence >= 90

def test_assessment_mixed_metrics():
    """2/4 metrics pass → FAIRLY_VALUED."""
    # ... test case ...
```

### 7.2 BDD Scenarios

```gherkin
Feature: Valuation Strategy assesses stock metrics

  Scenario: All metrics align - Stock is UNDERVALUED
    Given a stock with metrics:
      | metric | value |
      | P/E    | 12.0  |
      | P/B    | 0.8   |
      | P/CF   | 6.0   |
      | Debt   | 100M  |
      | EPS    | ₹50   |
    When I assess valuation
    Then score is UNDERVALUED
    And confidence >= 90
    And reason includes "P/E 12 (excellent) + P/B 0.8 (excellent) + P/CF 6 (excellent) + Debt low (excellent)"

  Scenario: Negative EPS - Skip P/E, reduce confidence
    Given a stock with metrics:
      | metric | value  |
      | P/E    | n/a    |
      | P/B    | 0.8    |
      | P/CF   | 6.0    |
      | EPS    | -₹5    |
    When I assess valuation
    Then reason includes "P/E [skip: negative earnings]"
    And confidence reduced by 10% (fewer valid metrics)
```

---

## 8. Summary: MVP Valuation Strategy Design

> **SUPERSEDED by `openspec/changes/valuation-model-v2` (2026-09-27).**
> The "Phase 1+ Evolution" column on this table already shipped, and it shipped
> differently from what was predicted here. Two predictions were specifically
> wrong and are called out below so nobody implements against this document:
>
> - **"AND-based … weighted scoring *if needed*"** — weighting was not optional
>   and not a later phase. It is the only model. Signals that lack evidence
>   abstain individually rather than vetoing the result, which is the opposite
>   of AND semantics.
> - **"Code-based constants"** — thresholds are configuration, resolved per
>   sector from a profile registry, not constants. Only Finance has a dedicated
>   profile; other sectors fall back to the default profile.
> - **"Fixed thresholds"** — scoring is a continuous composite in `[-1, 1]`,
>   banded at the end, not a pass/fail test on absolute multiples.
>
> Current requirements:
> `openspec/changes/valuation-model-v2/specs/valuation-weighting/spec.md`,
> `.../specs/sector-benchmarking/spec.md`.
> The table is kept as a design record, not as a description of the system.

| Aspect | MVP Decision | Phase 1+ Evolution |
|--------|--------------|-------------------|
| **Rule Complexity** | Fixed thresholds | Feature flags, A/B tests |
| **Logic** | AND-based (all metrics must pass) | Weighted scoring if needed |
| **Configuration** | Code-based constants | Database-driven rules |
| **Confidence Calculation** | Alignment score averaging | Probabilistic scoring |
| **Edge Cases** | Per-strategy handling | Unified validation layer |
| **Extensibility** | Infrastructure prepared | BankingStockStrategy, etc. |
| **Strategies Implemented** | NormalValuationStrategy only | Sector-specific (Phase 1+) |
| **Learned Rules** | Data collected for Phase 2 | AI optimization (Phase 2) |

---

## 9. References

**Linked to**: 
- spec.md:3.3 (ValuationAssessment aggregate)
- plan.md:2.2 (Valuation Analysis Context patterns)
- tasks.md:Story-2.4 (Implement Valuation Strategy)
- tests.md:2.3 (Domain Logic Tests)

**Related Patterns**:
- Strategy Pattern (GoF)
- Factory Pattern (GoF)
- Alignment Scoring (custom domain pattern)

**Constitution Version**: spec-v0.1.1-refinement (Phase 3.1 Deep-Dive)
