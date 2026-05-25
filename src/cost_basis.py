"""
Cost basis calculation engine — FIFO, LIFO, HIFO.

Ported from Exit Velocity Cost-Basis Tracker spreadsheet logic.
Built to match IRS guidance: Notice 2014-21, Rev. Proc. 2019-09, Pub 550.

All amounts in USD. All dates ISO 8601 (YYYY-MM-DD).
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum
from typing import List, Tuple, Literal


# ─────────────────────────────────────────────────────────────────────
# Types
# ─────────────────────────────────────────────────────────────────────

class TxType(str, Enum):
    BUY = "buy"
    SELL = "sell"


@dataclass
class Transaction:
    """A single buy or sell. BTC amounts are positive for both."""
    date: date
    type: TxType
    btc: Decimal           # always positive
    usd: Decimal           # always positive (cost for buy, proceeds for sell)
    fee_usd: Decimal = Decimal("0")  # optional fee
    label: str = ""        # optional user note (e.g. "Strike DCA")

    @property
    def price(self) -> Decimal:
        """Effective price per BTC."""
        if self.btc == 0:
            return Decimal("0")
        return (self.usd / self.btc).quantize(Decimal("0.01"))


@dataclass
class Lot:
    """A specific buy that we're matching against a sell."""
    acquired: date
    btc_remaining: Decimal
    cost_basis_per_btc: Decimal   # USD per BTC (includes fee allocation)
    original_btc: Decimal
    label: str = ""


@dataclass
class DisposalEvent:
    """A match between sold BTC and a specific lot — taxable event."""
    sell_date: date
    acquire_date: date
    btc: Decimal
    proceeds: Decimal              # what we got for this slice
    cost_basis: Decimal            # what this slice cost us
    gain: Decimal                  # proceeds - cost_basis
    holding_period_days: int
    is_long_term: bool             # >= 365 days
    label: str = ""

    @property
    def gain_per_btc(self) -> Decimal:
        if self.btc == 0:
            return Decimal("0")
        return (self.gain / self.btc).quantize(Decimal("0.01"))


@dataclass
class TaxSummary:
    """Aggregate result for a single tax year."""
    method: str
    year: int
    total_proceeds: Decimal
    total_cost_basis: Decimal
    total_gain: Decimal
    short_term_gain: Decimal
    long_term_gain: Decimal
    short_term_btc: Decimal
    long_term_btc: Decimal
    disposals: List[DisposalEvent] = field(default_factory=list)
    remaining_lots: List[Lot] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


# ─────────────────────────────────────────────────────────────────────
# Core engine
# ─────────────────────────────────────────────────────────────────────

Method = Literal["FIFO", "LIFO", "HIFO"]


def _sort_lots(lots: List[Lot], method: Method) -> List[Lot]:
    """Order lots based on accounting method for next sell to consume."""
    if method == "FIFO":
        # earliest acquired first
        return sorted(lots, key=lambda l: l.acquired)
    if method == "LIFO":
        # most recent acquired first
        return sorted(lots, key=lambda l: l.acquired, reverse=True)
    if method == "HIFO":
        # highest cost basis first (minimizes gain)
        return sorted(lots, key=lambda l: l.cost_basis_per_btc, reverse=True)
    raise ValueError(f"Unknown method: {method}")


def _holding_period(acquire: date, sell: date) -> Tuple[int, bool]:
    """Return (days, is_long_term). Long-term = held > 1 year (365 days)."""
    days = (sell - acquire).days
    is_long = days >= 365
    return days, is_long


def calculate(
    transactions: List[Transaction],
    method: Method = "FIFO",
    tax_year: int | None = None,
) -> TaxSummary:
    """
    Process a chronological list of buy/sell transactions and return
    a TaxSummary including all disposal events and remaining lots.

    Args:
        transactions: list of Transaction objects (will be sorted by date)
        method: FIFO, LIFO, or HIFO
        tax_year: filter disposals to a specific calendar year (None = all)

    Returns:
        TaxSummary
    """
    # sort chronologically — required for accurate matching
    txs = sorted(transactions, key=lambda t: t.date)

    lots: List[Lot] = []
    disposals: List[DisposalEvent] = []
    warnings: List[str] = []

    for tx in txs:
        if tx.type == TxType.BUY:
            # cost basis includes fees allocated to this buy
            total_cost = tx.usd + tx.fee_usd
            per_btc = (total_cost / tx.btc).quantize(Decimal("0.0001")) if tx.btc > 0 else Decimal("0")
            lots.append(Lot(
                acquired=tx.date,
                btc_remaining=tx.btc,
                cost_basis_per_btc=per_btc,
                original_btc=tx.btc,
                label=tx.label,
            ))
            continue

        # SELL — consume from lots in order dictated by method
        btc_to_sell = tx.btc
        # proceeds per BTC (net of fees on the sale)
        net_proceeds_total = tx.usd - tx.fee_usd
        proceeds_per_btc = (net_proceeds_total / tx.btc).quantize(Decimal("0.0001")) if tx.btc > 0 else Decimal("0")

        # sort lots for this disposal
        ordered = _sort_lots([l for l in lots if l.btc_remaining > 0], method)

        for lot in ordered:
            if btc_to_sell <= 0:
                break
            if lot.btc_remaining <= 0:
                continue

            consumed = min(lot.btc_remaining, btc_to_sell)
            proceeds = (consumed * proceeds_per_btc).quantize(Decimal("0.01"))
            cost = (consumed * lot.cost_basis_per_btc).quantize(Decimal("0.01"))
            gain = proceeds - cost
            days, is_long = _holding_period(lot.acquired, tx.date)

            disposals.append(DisposalEvent(
                sell_date=tx.date,
                acquire_date=lot.acquired,
                btc=consumed,
                proceeds=proceeds,
                cost_basis=cost,
                gain=gain,
                holding_period_days=days,
                is_long_term=is_long,
                label=lot.label,
            ))

            lot.btc_remaining -= consumed
            btc_to_sell -= consumed

        if btc_to_sell > 0:
            warnings.append(
                f"⚠️ {tx.date}: Sold {btc_to_sell} BTC with no remaining lots to match. "
                "This indicates missing buy history. The unmatched portion has $0 cost basis (taxed as 100% gain)."
            )
            # treat unmatched as $0 basis disposals
            unmatched_proceeds = (btc_to_sell * proceeds_per_btc).quantize(Decimal("0.01"))
            disposals.append(DisposalEvent(
                sell_date=tx.date,
                acquire_date=tx.date,  # placeholder
                btc=btc_to_sell,
                proceeds=unmatched_proceeds,
                cost_basis=Decimal("0"),
                gain=unmatched_proceeds,
                holding_period_days=0,
                is_long_term=False,
                label="UNMATCHED",
            ))

    # Filter by tax year if requested
    if tax_year is not None:
        year_disposals = [d for d in disposals if d.sell_date.year == tax_year]
    else:
        year_disposals = disposals

    # Aggregate
    total_proceeds = sum((d.proceeds for d in year_disposals), Decimal("0"))
    total_cost = sum((d.cost_basis for d in year_disposals), Decimal("0"))
    total_gain = total_proceeds - total_cost
    short_gain = sum((d.gain for d in year_disposals if not d.is_long_term), Decimal("0"))
    long_gain = sum((d.gain for d in year_disposals if d.is_long_term), Decimal("0"))
    short_btc = sum((d.btc for d in year_disposals if not d.is_long_term), Decimal("0"))
    long_btc = sum((d.btc for d in year_disposals if d.is_long_term), Decimal("0"))

    remaining = [l for l in lots if l.btc_remaining > 0]

    return TaxSummary(
        method=method,
        year=tax_year or 0,
        total_proceeds=total_proceeds.quantize(Decimal("0.01")),
        total_cost_basis=total_cost.quantize(Decimal("0.01")),
        total_gain=total_gain.quantize(Decimal("0.01")),
        short_term_gain=short_gain.quantize(Decimal("0.01")),
        long_term_gain=long_gain.quantize(Decimal("0.01")),
        short_term_btc=short_btc.quantize(Decimal("0.00000001")),
        long_term_btc=long_btc.quantize(Decimal("0.00000001")),
        disposals=year_disposals,
        remaining_lots=remaining,
        warnings=warnings,
    )


def compare_methods(transactions: List[Transaction], tax_year: int | None = None) -> dict:
    """Run all 3 methods and return summaries for side-by-side comparison."""
    return {
        m: calculate(transactions, method=m, tax_year=tax_year)
        for m in ("FIFO", "LIFO", "HIFO")
    }


# ─────────────────────────────────────────────────────────────────────
# CSV parsing (flexible — handles multiple exchange formats)
# ─────────────────────────────────────────────────────────────────────

def parse_csv(csv_text: str) -> List[Transaction]:
    """
    Parse a CSV string into Transactions. Tries common formats:
    - Coinbase Pro: timestamp, side, size, price, fee, total
    - Strike: created, type, btc_amount, usd_amount
    - Kraken: time, type, vol, price, fee
    - Generic: date, type, btc, usd, fee, label

    Returns list of Transactions sorted by date.
    """
    import csv
    import io

    reader = csv.DictReader(io.StringIO(csv_text))
    txs: List[Transaction] = []

    for row in reader:
        # normalize keys to lowercase
        r = {k.lower().strip(): (v or "").strip() for k, v in row.items() if k}

        # detect date column
        date_str = (
            r.get("date") or r.get("time") or r.get("timestamp")
            or r.get("created") or r.get("created_at") or ""
        )
        if not date_str:
            continue
        # try multiple date formats
        parsed_date = None
        for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S",
                    "%m/%d/%Y", "%m/%d/%y", "%Y-%m-%dT%H:%M:%S.%fZ"):
            try:
                parsed_date = datetime.strptime(date_str.split(".")[0].replace("Z", ""), fmt.replace(".%f", "").replace("Z", "")).date()
                break
            except ValueError:
                continue
        if not parsed_date:
            try:
                parsed_date = datetime.fromisoformat(date_str.replace("Z", "+00:00")).date()
            except Exception:
                continue

        # detect type
        type_str = (r.get("type") or r.get("side") or r.get("action") or "").lower()
        if type_str in ("buy", "bought", "purchase", "b"):
            tx_type = TxType.BUY
        elif type_str in ("sell", "sold", "sale", "s"):
            tx_type = TxType.SELL
        else:
            continue

        # detect btc amount
        btc_str = (
            r.get("btc") or r.get("size") or r.get("vol")
            or r.get("amount") or r.get("btc_amount") or r.get("quantity") or "0"
        )
        try:
            btc = Decimal(btc_str.replace(",", ""))
        except Exception:
            continue

        # detect USD amount
        usd_str = (
            r.get("usd") or r.get("total") or r.get("usd_amount")
            or r.get("value") or r.get("proceeds") or r.get("cost") or "0"
        )
        # if missing, try price × btc
        if not usd_str or usd_str == "0":
            price_str = r.get("price") or "0"
            try:
                usd = Decimal(price_str.replace(",", "").replace("$", "")) * btc
            except Exception:
                continue
        else:
            try:
                usd = Decimal(usd_str.replace(",", "").replace("$", ""))
            except Exception:
                continue

        # detect fee
        fee_str = r.get("fee") or r.get("fees") or "0"
        try:
            fee = Decimal(fee_str.replace(",", "").replace("$", ""))
        except Exception:
            fee = Decimal("0")

        label = r.get("label") or r.get("exchange") or r.get("notes") or ""

        txs.append(Transaction(
            date=parsed_date,
            type=tx_type,
            btc=abs(btc),
            usd=abs(usd),
            fee_usd=abs(fee),
            label=label,
        ))

    return sorted(txs, key=lambda t: t.date)


# ─────────────────────────────────────────────────────────────────────
# Estimated tax liability
# ─────────────────────────────────────────────────────────────────────

# 2026 estimates (US federal only) — single filer simplified
# Long-term capital gains brackets
LTCG_BRACKETS = [
    (Decimal("48350"), Decimal("0.00")),     # 0% up to $48,350
    (Decimal("533400"), Decimal("0.15")),    # 15% up to $533,400
    (Decimal("999999999"), Decimal("0.20")), # 20% above
]

# Short-term gains taxed as ordinary income — simplified single filer
ORDINARY_BRACKETS = [
    (Decimal("11600"), Decimal("0.10")),
    (Decimal("47150"), Decimal("0.12")),
    (Decimal("100525"), Decimal("0.22")),
    (Decimal("191950"), Decimal("0.24")),
    (Decimal("243725"), Decimal("0.32")),
    (Decimal("609350"), Decimal("0.35")),
    (Decimal("999999999"), Decimal("0.37")),
]


def estimate_tax(short_term_gain: Decimal, long_term_gain: Decimal,
                 other_income: Decimal = Decimal("0")) -> dict:
    """
    Rough federal tax estimate. NOT TAX ADVICE.
    Assumes single filer, federal-only (no state), simplified.
    """
    def _bracket_tax(amount: Decimal, brackets) -> Decimal:
        if amount <= 0:
            return Decimal("0")
        tax = Decimal("0")
        remaining = amount
        prev_cap = Decimal("0")
        for cap, rate in brackets:
            slice_size = min(remaining, cap - prev_cap)
            if slice_size <= 0:
                break
            tax += slice_size * rate
            remaining -= slice_size
            prev_cap = cap
            if remaining <= 0:
                break
        return tax.quantize(Decimal("0.01"))

    # Short-term gains stack on top of ordinary income
    st_tax = _bracket_tax(other_income + max(short_term_gain, Decimal("0")), ORDINARY_BRACKETS) - \
             _bracket_tax(other_income, ORDINARY_BRACKETS)

    # Long-term gains use LTCG brackets
    lt_tax = _bracket_tax(max(long_term_gain, Decimal("0")), LTCG_BRACKETS)

    return {
        "short_term_tax_est": st_tax.quantize(Decimal("0.01")),
        "long_term_tax_est": lt_tax.quantize(Decimal("0.01")),
        "total_tax_est": (st_tax + lt_tax).quantize(Decimal("0.01")),
        "disclaimer": (
            "Rough federal estimate, single filer, 2026 brackets, no state tax. "
            "NOT TAX ADVICE. Consult a CPA for your actual liability."
        ),
    }
