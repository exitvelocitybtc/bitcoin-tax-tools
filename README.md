# bitcoin-tax-tools

> Free Bitcoin cost basis calculator. FIFO/LIFO/HIFO. IRS Form 8949. Privacy-first. Built by [Exit Velocity](https://exitvelocitybtc.substack.com).

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)

A small, dependency-free Python library for calculating Bitcoin capital gains using FIFO, LIFO, or HIFO cost basis methods. Generates IRS Form 8949 CSV output and estimates federal tax liability.

**No exchange API integrations. No cloud uploads. No subscriptions.** You paste your transactions, you get your numbers. Built for self-custody Bitcoiners who don't want to share their full transaction history with Koinly, CoinTracker, or anyone else.

## Why This Exists

Koinly and CoinTracker charge $49-499/year and require you to upload your entire transaction history to their cloud. For self-custody Bitcoiners, that's the opposite of why we're here.

A spreadsheet handles most of this. A 200-line Python library handles the rest. This is that library.

## Features

- ✅ **FIFO, LIFO, HIFO** cost basis methods
- ✅ **Side-by-side comparison** of all three (find your tax-optimal)
- ✅ **IRS Form 8949** CSV generation (Part I + Part II)
- ✅ **Federal tax estimate** (2026 single-filer brackets)
- ✅ **Holding period** classification (long-term >365 days, short-term <365)
- ✅ **Fee allocation** to cost basis and proceeds
- ✅ **CSV parsing** compatible with Coinbase, Kraken, Strike, River, generic formats
- ✅ **Decimal precision** (no floating-point errors)
- ✅ **Zero external dependencies** (pure stdlib)

## Installation

```bash
# Clone the repo
git clone https://github.com/exitvelocitybtc/bitcoin-tax-tools.git
cd bitcoin-tax-tools

# Or copy the two files directly:
# - src/cost_basis.py
# - src/tax_lots.py
```

Pure Python 3.9+. Zero pip dependencies.

## Quick Start

```python
from cost_basis import parse_csv, calculate, compare_methods, estimate_tax
from tax_lots import generate_combined_8949

csv_text = """date,type,btc,usd,fee,label
2023-01-15,buy,0.05,1450,5,Strike DCA
2023-03-22,buy,0.04,1200,5,Strike DCA
2024-08-01,sell,0.03,1800,10,Took some profit"""

txs = parse_csv(csv_text)
result = calculate(txs, method="HIFO", tax_year=2024)

print(f"Total gain:      ${result.total_gain}")
print(f"Long-term:       ${result.long_term_gain}")
print(f"Short-term:      ${result.short_term_gain}")
print(f"Disposals:       {len(result.disposals)}")

# Estimate federal tax
tax = estimate_tax(result.short_term_gain, result.long_term_gain)
print(f"Est. fed tax:    ${tax['total_tax_est']}")

# Compare methods side-by-side
all_methods = compare_methods(txs, tax_year=2024)
for method, summary in all_methods.items():
    print(f"{method}: ${summary.total_gain}")

# Generate IRS Form 8949 CSVs
short_csv, long_csv = generate_combined_8949(result.disposals)
print(long_csv)  # Part II
```

## Cost Basis Methods Explained

- **FIFO** (First-In-First-Out): Default IRS method. Sells your oldest BTC first. Usually highest gain.
- **LIFO** (Last-In-First-Out): Sells your most recent BTC first. Often lower gain than FIFO if BTC has appreciated.
- **HIFO** (Highest-In-First-Out): Sells your highest-cost BTC first. Minimizes gain. Usually best for tax optimization, allowed under IRS specific-identification rules with proper records.

## What This Library Does NOT Do

- ❌ Tax advice (this is software, not a CPA)
- ❌ State tax calculations (federal only)
- ❌ Multi-coin support (BTC only by design; we don't believe in shitcoins)
- ❌ Mining income classification (you handle that separately)
- ❌ Self-employment tax math (consult a CPA)
- ❌ Exchange API integrations (paste your CSV, that's it)

## CSV Format

Required columns (header row):
- `date` — ISO format `YYYY-MM-DD` (or common formats like `MM/DD/YYYY`)
- `type` — `buy` or `sell`
- `btc` — BTC amount (positive)
- `usd` — USD amount (positive — cost for buys, proceeds for sells)

Optional:
- `fee` — fee in USD
- `label` — note (e.g. "Strike DCA", "River bonus")

Example:
```csv
date,type,btc,usd,fee,label
2023-01-15,buy,0.05,1450,5,Strike DCA
2024-08-01,sell,0.03,1800,10,Profit
```

## Tests

```bash
cd tests
python3 test_cost_basis.py
```

## Related Projects

If you want a hosted, no-install version:
- 🌐 [bitcoin-tax-calculator.exitvelocitybtc.com](https://huggingface.co/spaces/exitvelocitybtc/bitcoin-tax-calculator) — free web version on Hugging Face Spaces
- 📦 [Bitcoin Holder Toolkit](https://exitvelocity.gumroad.com/l/ntwxnd) — $24.99 lifetime spreadsheet bundle (sats stacking + cost basis + bundle)

## About Exit Velocity

Built and maintained by [Exit Velocity](https://exitvelocitybtc.substack.com) — a Bitcoin education brand.

- 📧 [The Receipt newsletter](https://exitvelocitybtc.substack.com) (free weekly)
- 🎧 [The Receipt podcast](https://open.spotify.com/show/24eXpQnRUtSsLB0GK3Cp9J) on Spotify
- ⚡ [Fountain FM](https://fountain.fm/show/Q48WBr6nT3mrbwMZ8ydY) — Lightning zaps welcome
- 📺 [YouTube](https://youtube.com/@ExitVelocity)
- 🟣 [Nostr](https://primal.net/Justincredible)

## Contributing

PRs welcome. Especially:
- Additional exchange CSV format support
- Edge cases in cost basis logic
- Documentation improvements

For tax law corrections, please cite IRS Publication, Rev. Proc., or Notice numbers.

## Disclaimer

This software is for educational use. It is NOT tax advice. The federal tax estimate is a rough calculation (single filer, 2026 brackets, no state tax, no NIIT, no AMT). Your actual tax situation requires a CPA's review.

## License

MIT. Use it however you want. If you build something cool with it, let us know — `exitvelocitybtc@gmail.com`.

---

**Think in Bitcoin.**
