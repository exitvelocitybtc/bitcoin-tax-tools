"""
IRS Form 8949 generation.

Produces a CSV in the format taxpayers can use to populate Form 8949
(Sales and Other Dispositions of Capital Assets).

Schema matches IRS 2025 Form 8949 column order:
  (a) Description
  (b) Date acquired
  (c) Date sold
  (d) Proceeds
  (e) Cost or other basis
  (f) Code (blank for normal disposals)
  (g) Adjustment amount (blank)
  (h) Gain or loss

Long-term and short-term go on separate forms — we produce both as CSVs.
"""

from __future__ import annotations
import csv
import io
from decimal import Decimal
from typing import List

from cost_basis import DisposalEvent


def disposal_to_form_8949_row(d: DisposalEvent) -> dict:
    """Convert a DisposalEvent to IRS Form 8949 row dict."""
    btc_str = f"{d.btc.normalize():f} BTC"
    return {
        "(a) Description of property": btc_str,
        "(b) Date acquired (MM/DD/YYYY)": d.acquire_date.strftime("%m/%d/%Y"),
        "(c) Date sold (MM/DD/YYYY)": d.sell_date.strftime("%m/%d/%Y"),
        "(d) Proceeds (USD)": f"{d.proceeds:.2f}",
        "(e) Cost or other basis (USD)": f"{d.cost_basis:.2f}",
        "(f) Code, if any": "",
        "(g) Amount of adjustment": "",
        "(h) Gain or (loss) (USD)": f"{d.gain:.2f}",
    }


def generate_form_8949_csv(disposals: List[DisposalEvent], long_term: bool) -> str:
    """
    Generate a Form 8949 CSV for either long-term or short-term disposals.

    Returns CSV text. The user copies this into Form 8949 Part I (short-term)
    or Part II (long-term) of their tax return.
    """
    filtered = [d for d in disposals if d.is_long_term == long_term]

    output = io.StringIO()
    fieldnames = [
        "(a) Description of property",
        "(b) Date acquired (MM/DD/YYYY)",
        "(c) Date sold (MM/DD/YYYY)",
        "(d) Proceeds (USD)",
        "(e) Cost or other basis (USD)",
        "(f) Code, if any",
        "(g) Amount of adjustment",
        "(h) Gain or (loss) (USD)",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()

    for d in sorted(filtered, key=lambda x: x.sell_date):
        writer.writerow(disposal_to_form_8949_row(d))

    # Append totals row
    if filtered:
        totals = {fn: "" for fn in fieldnames}
        totals["(a) Description of property"] = "TOTALS"
        totals["(d) Proceeds (USD)"] = f"{sum(d.proceeds for d in filtered):.2f}"
        totals["(e) Cost or other basis (USD)"] = f"{sum(d.cost_basis for d in filtered):.2f}"
        totals["(h) Gain or (loss) (USD)"] = f"{sum(d.gain for d in filtered):.2f}"
        writer.writerow(totals)

    return output.getvalue()


def generate_combined_8949(disposals: List[DisposalEvent]) -> tuple[str, str]:
    """
    Generate both short-term (Part I) and long-term (Part II) Form 8949 CSVs.

    Returns:
        (short_term_csv, long_term_csv)
    """
    short = generate_form_8949_csv(disposals, long_term=False)
    long = generate_form_8949_csv(disposals, long_term=True)
    return short, long
