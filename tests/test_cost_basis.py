#!/usr/bin/env python3
"""Unit tests for cost_basis.py — verify correctness across methods."""

import sys
from decimal import Decimal
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from cost_basis import (
    Transaction, TxType, calculate, compare_methods, parse_csv, estimate_tax,
)


def test_fifo_basic():
    """Basic FIFO: oldest lot consumed first."""
    txs = [
        Transaction(date=date(2023, 1, 1), type=TxType.BUY, btc=Decimal("0.1"), usd=Decimal("2000")),
        Transaction(date=date(2023, 6, 1), type=TxType.BUY, btc=Decimal("0.1"), usd=Decimal("3000")),
        Transaction(date=date(2024, 1, 1), type=TxType.SELL, btc=Decimal("0.05"), usd=Decimal("2500")),
    ]
    result = calculate(txs, method="FIFO")
    # Should consume from the 2023-01-01 lot (cost basis $20K/BTC)
    # 0.05 BTC × $20K = $1000 cost basis
    # 0.05 BTC × $50K = $2500 proceeds
    # Gain: $1500
    assert result.total_gain == Decimal("1500.00"), f"Expected $1500, got {result.total_gain}"
    print("✓ test_fifo_basic")


def test_hifo_picks_highest_cost():
    """HIFO should pick the highest-cost lot to minimize gain."""
    txs = [
        Transaction(date=date(2023, 1, 1), type=TxType.BUY, btc=Decimal("0.1"), usd=Decimal("2000")),  # $20K/BTC
        Transaction(date=date(2023, 6, 1), type=TxType.BUY, btc=Decimal("0.1"), usd=Decimal("4000")),  # $40K/BTC
        Transaction(date=date(2024, 1, 1), type=TxType.SELL, btc=Decimal("0.05"), usd=Decimal("2500")),
    ]
    result = calculate(txs, method="HIFO")
    # HIFO consumes from the $40K/BTC lot
    # 0.05 BTC × $40K = $2000 cost basis
    # 0.05 BTC × $50K = $2500 proceeds
    # Gain: $500 (much less than FIFO's would-be $1500)
    assert result.total_gain == Decimal("500.00"), f"Expected $500, got {result.total_gain}"
    print("✓ test_hifo_picks_highest_cost")


def test_long_term_vs_short_term():
    """Holding period >365 days = long-term."""
    txs = [
        Transaction(date=date(2023, 1, 1), type=TxType.BUY, btc=Decimal("0.1"), usd=Decimal("2000")),
        Transaction(date=date(2024, 1, 1), type=TxType.SELL, btc=Decimal("0.05"), usd=Decimal("2500")),  # exactly 365 days
        Transaction(date=date(2023, 6, 1), type=TxType.BUY, btc=Decimal("0.1"), usd=Decimal("2000")),
        Transaction(date=date(2023, 12, 1), type=TxType.SELL, btc=Decimal("0.05"), usd=Decimal("2500")),  # 183 days
    ]
    result = calculate(txs, method="FIFO")
    assert result.long_term_gain > 0, "Should have long-term gain"
    assert result.short_term_gain > 0, "Should have short-term gain"
    print("✓ test_long_term_vs_short_term")


def test_fee_allocation():
    """Fees should be allocated to cost basis (buy) and reduce proceeds (sell)."""
    txs = [
        Transaction(date=date(2023, 1, 1), type=TxType.BUY, btc=Decimal("0.1"), usd=Decimal("2000"), fee_usd=Decimal("10")),
        Transaction(date=date(2024, 6, 1), type=TxType.SELL, btc=Decimal("0.1"), usd=Decimal("3000"), fee_usd=Decimal("15")),
    ]
    result = calculate(txs, method="FIFO")
    # Cost basis: $2010 (purchase + fee)
    # Proceeds: $2985 (sale - fee)
    # Gain: $975
    assert result.total_gain == Decimal("975.00"), f"Expected $975, got {result.total_gain}"
    print("✓ test_fee_allocation")


def test_unmatched_sell_warning():
    """Selling more BTC than you've bought should produce a warning."""
    txs = [
        Transaction(date=date(2024, 1, 1), type=TxType.SELL, btc=Decimal("0.1"), usd=Decimal("5000")),
    ]
    result = calculate(txs, method="FIFO")
    assert len(result.warnings) > 0, "Should have warning about unmatched sell"
    print("✓ test_unmatched_sell_warning")


def test_compare_methods():
    """compare_methods should return all 3 methods."""
    txs = [
        Transaction(date=date(2023, 1, 1), type=TxType.BUY, btc=Decimal("0.1"), usd=Decimal("2000")),
        Transaction(date=date(2023, 6, 1), type=TxType.BUY, btc=Decimal("0.1"), usd=Decimal("4000")),
        Transaction(date=date(2024, 6, 1), type=TxType.SELL, btc=Decimal("0.1"), usd=Decimal("5000")),
    ]
    results = compare_methods(txs)
    assert set(results.keys()) == {"FIFO", "LIFO", "HIFO"}
    # HIFO should produce lowest gain
    assert results["HIFO"].total_gain <= results["FIFO"].total_gain
    print("✓ test_compare_methods")


def test_csv_parsing():
    """Basic CSV parsing should work for common format."""
    csv_text = """date,type,btc,usd,fee
2023-01-15,buy,0.05,1450,5
2024-08-01,sell,0.03,1800,10"""
    txs = parse_csv(csv_text)
    assert len(txs) == 2
    assert txs[0].type == TxType.BUY
    assert txs[1].type == TxType.SELL
    print("✓ test_csv_parsing")


def test_tax_estimate():
    """Tax estimate should return reasonable numbers."""
    result = estimate_tax(
        short_term_gain=Decimal("1000"),
        long_term_gain=Decimal("5000"),
    )
    assert result["total_tax_est"] > Decimal("0")
    assert "disclaimer" in result
    print("✓ test_tax_estimate")


def test_tax_year_filter():
    """Filtering by tax year should only include disposals in that year."""
    txs = [
        Transaction(date=date(2023, 1, 1), type=TxType.BUY, btc=Decimal("0.2"), usd=Decimal("4000")),
        Transaction(date=date(2024, 6, 1), type=TxType.SELL, btc=Decimal("0.05"), usd=Decimal("2500")),
        Transaction(date=date(2025, 6, 1), type=TxType.SELL, btc=Decimal("0.05"), usd=Decimal("3000")),
    ]
    r2024 = calculate(txs, method="FIFO", tax_year=2024)
    r2025 = calculate(txs, method="FIFO", tax_year=2025)
    assert len(r2024.disposals) == 1
    assert len(r2025.disposals) == 1
    print("✓ test_tax_year_filter")


if __name__ == "__main__":
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    print(f"Running {len(tests)} tests...")
    print()
    for t in tests:
        t()
    print()
    print(f"✅ All {len(tests)} tests passed")
