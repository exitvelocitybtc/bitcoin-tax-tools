#!/usr/bin/env python3
"""
Quickstart example for bitcoin-tax-tools.

Run: python3 examples/quickstart.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from cost_basis import parse_csv, calculate, compare_methods, estimate_tax
from tax_lots import generate_combined_8949


# Example: someone who started DCAing in 2023, took some profit in 2024
CSV = """date,type,btc,usd,fee,label
2023-01-15,buy,0.05,1450,5,Strike DCA
2023-03-22,buy,0.04,1200,5,Strike DCA
2023-06-10,buy,0.06,1850,5,Strike DCA
2024-02-14,buy,0.025,1100,5,River bonus
2024-08-01,sell,0.03,1800,10,Took some profit
2025-11-20,sell,0.05,4000,15,Tax-loss harvest test"""

print("📊 Bitcoin Tax Tools — Quickstart\n")

# Step 1: Parse transactions
txs = parse_csv(CSV)
print(f"Parsed {len(txs)} transactions")
for t in txs:
    print(f"  {t.date} {t.type.value:4s} {t.btc} BTC @ ${t.price}")

# Step 2: Compare all 3 methods
print("\n=== Method Comparison ===")
comparison = compare_methods(txs)
print(f"{'Method':6} {'Total Gain':>12} {'LT':>10} {'ST':>10} {'Est Tax':>10}")
for method, summary in comparison.items():
    tax = estimate_tax(summary.short_term_gain, summary.long_term_gain)
    print(f"{method:6} {'$' + str(summary.total_gain):>12} {'$' + str(summary.long_term_gain):>10} "
          f"{'$' + str(summary.short_term_gain):>10} {'$' + str(tax['total_tax_est']):>10}")

# Step 3: Pick the tax-optimal method
optimal = min(comparison.items(), key=lambda kv: kv[1].total_gain)
print(f"\nTax-optimal method: {optimal[0]} (saves ${comparison['FIFO'].total_gain - optimal[1].total_gain})")

# Step 4: Generate Form 8949
print(f"\n=== IRS Form 8949 ({optimal[0]}) ===")
short, long = generate_combined_8949(optimal[1].disposals)
if long:
    print("\nPart II (Long-term):")
    print(long)
if short.strip().split("\n")[-1] != short.strip().split("\n")[0]:  # has data rows
    print("\nPart I (Short-term):")
    print(short)
