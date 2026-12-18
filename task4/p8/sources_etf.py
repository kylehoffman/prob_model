"""ETF share-count parsers, availability rules, split alignment, and floor checks.

All functions in this module are deterministic and operate strictly on supplied
bytes, DataFrames, or records without consulting scanner ``market_cap``.
"""
from __future__ import annotations

from datetime import date, datetime
from html.parser import HTMLParser
import csv
import io
import json
import re
import zipfile
import xml.etree.ElementTree as ET

import pandas as pd

FLOOR_DOLLARS = 10_000_000_000

UNKNOWN_REASONS = (
    "no_sponsor_history",
    "future_or_same_day_filing",
    "stale_units",
    "missing_class_identity",
    "multi_class_pooled",
    "duplicate_or_revised_conflict",
    "unresolved_split",
    "missing_price",
    "missing_nav_for_nport",
)


class _TableParser(HTMLParser):
    """Minimal HTML table extractor preserving cell text per row."""

    def __init__(self) -> None:
        super().__init__()
        self.tables: list[list[list[str]]] = []
        self._table: list[list[str]] | None = None
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self._table = []
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._cell is not None:
            text = " ".join("".join(self._cell).replace("\u200c", "").split())
            self._row.append(text)
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if any(self._row):
                self._table.append(self._row)
            self._row = None
        elif tag == "table" and self._table is not None:
            if self._table:
                self.tables.append(self._table)
            self._table = None


def parse_ssga_navhist(raw_bytes: bytes) -> pd.DataFrame:
    """Parse State Street SPDR ``navhist-us-en-*.xlsx`` bytes using stdlib XML."""
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            sroot = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sroot:
                shared.append("".join(t.text or "" for t in si.iter() if t.tag.endswith("}t")))
        ws = ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))
        rows: list[list[str]] = []
        for row in ws.findall(".//{*}sheetData/{*}row"):
            vals: list[str] = []
            for cell in row:
                ctype = cell.attrib.get("t")
                vel = cell.find("{*}v")
                if vel is None:
                    isel = cell.find("{*}is")
                    vals.append(
                        "".join(x.text or "" for x in isel.iter() if x.tag.endswith("}t"))
                        if isel is not None
                        else ""
                    )
                else:
                    raw = vel.text or ""
                    vals.append(shared[int(raw)] if ctype == "s" else raw)
            rows.append(vals)

    header_idx = next(
        (i for i, r in enumerate(rows[:10]) if len(r) >= 4 and r[0].strip() == "Date" and "Shares Outstanding" in r[2]),
        None,
    )
    if header_idx is None:
        raise ValueError("Missing Date / Shares Outstanding header in SSGA navhist XLSX")

    records = []
    for r in rows[header_idx + 1 :]:
        if len(r) < 4 or not r[0].strip() or r[0].strip().startswith("Source"):
            continue
        d_str, nav_s, sh_s, aum_s = (x.strip() for x in r[:4])
        if "-" in (nav_s, sh_s) or not sh_s or not nav_s:
            continue
        try:
            obs_date = datetime.strptime(d_str, "%d-%b-%Y").date()
            nav = float(nav_s)
            shares = float(sh_s)
            net_assets = float(aum_s) if aum_s not in ("", "-") else nav * shares
        except ValueError:
            continue
        if shares > 0 and nav > 0:
            records.append(
                {
                    "date": obs_date,
                    "nav": nav,
                    "shares": shares,
                    "net_assets": net_assets,
                }
            )
    df = pd.DataFrame(records)
    if df.empty:
        raise ValueError("No valid daily rows found in SSGA navhist XLSX")
    return df.sort_values("date").reset_index(drop=True)


def parse_proshares_nav(raw_bytes: bytes, expected_ticker: str | None = None) -> pd.DataFrame:
    """Parse ProShares ``*-historical_nav.csv`` bytes; converts ``Shares Outstanding (000)`` to shares."""
    text = raw_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    required = {"Date", "Ticker", "NAV", "Shares Outstanding (000)", "Assets Under Management"}
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        raise ValueError(f"Unexpected ProShares CSV headers: {reader.fieldnames}")

    records = []
    for row in reader:
        if expected_ticker and row["Ticker"].strip() != expected_ticker:
            continue
        try:
            obs_date = datetime.strptime(row["Date"].strip(), "%m/%d/%Y").date()
            nav = float(row["NAV"].replace(",", ""))
            shares_000 = float(row["Shares Outstanding (000)"].replace(",", ""))
            aum = float(row["Assets Under Management"].replace(",", ""))
        except (ValueError, AttributeError):
            continue
        shares = shares_000 * 1000.0
        if shares > 0 and nav > 0:
            records.append({"date": obs_date, "nav": nav, "shares": shares, "net_assets": aum})
    df = pd.DataFrame(records)
    if df.empty:
        raise ValueError("No valid rows found in ProShares CSV")
    return df.sort_values("date").reset_index(drop=True)


def parse_invesco_navs(raw_bytes: bytes) -> pd.DataFrame:
    """Parse Invesco ``dng-api`` ``/navs`` JSON into daily ``date`` and ``nav``."""
    payload = json.loads(raw_bytes.decode("utf-8"))
    records = []
    for series in payload.get("lineChartData", []):
        if series.get("type") == "NAV":
            for pt in series.get("data", []):
                try:
                    obs_date = datetime.strptime(pt["date"].strip(), "%m/%d/%Y").date()
                    val = float(pt["value"])
                except (KeyError, ValueError):
                    continue
                if val > 0:
                    records.append({"date": obs_date, "nav": val})
    df = pd.DataFrame(records)
    if df.empty:
        raise ValueError("No NAV series found in Invesco JSON")
    return df.drop_duplicates(subset=["date"]).sort_values("date").reset_index(drop=True)


def _clean_num(token: str) -> float | None:
    """Extract positive numeric value from formatted HTML cell string."""
    s = token.strip().replace("$", "").replace(",", "").replace("(", "-").replace(")", "")
    if not s or s in ("-", "—", "–", "N/A"):
        return None
    m = re.fullmatch(r"-?\d+(?:\.\d+)?", s)
    return float(s) if m else None


def parse_html_tables(html_fragment: str) -> list[list[list[str]]]:
    """Parse HTML fragment into cleaned table row/cell lists."""
    parser = _TableParser()
    parser.feed(html_fragment)
    return parser.tables


def extract_numbers_from_row(cells: list[str]) -> list[float]:
    """Return numeric cell values left-to-right from a table row."""
    out: list[float] = []
    for cell in cells:
        val = _clean_num(cell)
        if val is not None:
            out.append(val)
    return out


def select_ncsr_observation(
    records: list[dict],
    refresh_date: date,
    max_age_days: int | None = 180,
    allow_same_day: bool = False,
) -> dict:
    """Select an eligible N-CSR / N-CSRS class share count strictly prior to refresh.

    Each input record expects: ``report_date`` (date), ``filing_date`` (date),
    ``shares`` (float | None), ``class_verified`` (bool), optional ``form`` (str),
    ``accession`` (str), ``nav`` (float | None), ``net_assets`` (float | None),
    ``split_basis`` (str), ``url`` (str).
    """
    if not records:
        return {"status": "unknown", "reason": "no_sponsor_history"}

    verified = [r for r in records if r.get("class_verified", False) and (r.get("shares") or 0) > 0]
    if not verified:
        return {"status": "unknown", "reason": "missing_class_identity"}

    # Causality check: report_date <= filing_date < refresh_date (unless allow_same_day)
    if allow_same_day:
        causal = [r for r in verified if r["report_date"] <= r["filing_date"] <= refresh_date]
    else:
        causal = [r for r in verified if r["report_date"] <= r["filing_date"] < refresh_date]

    if not causal:
        return {"status": "unknown", "reason": "future_or_same_day_filing"}

    # Freshness check: 0 < age <= max_age_days (or > 0 if unbounded)
    if max_age_days is None:
        fresh = [r for r in causal if (refresh_date - r["report_date"]).days > 0]
    else:
        fresh = [
            r
            for r in causal
            if 0 < (refresh_date - r["report_date"]).days <= max_age_days
        ]
    if not fresh:
        return {"status": "unknown", "reason": "stale_units"}

    # Latest measurement period, then latest pre-refresh filing (handles amendments / revisions)
    win_key = max((r["report_date"], r["filing_date"]) for r in fresh)
    matches = [r for r in fresh if (r["report_date"], r["filing_date"]) == win_key]

    # Conflicting duplicate records at the exact same (report_date, filing_date) must abstain
    distinct_shares = {round(float(r["shares"]), 6) for r in matches}
    if len(distinct_shares) != 1:
        return {"status": "unknown", "reason": "duplicate_or_revised_conflict"}

    # Check if an earlier filing existed for the winning report_date (revised/amended)
    same_period = [r for r in fresh if r["report_date"] == win_key[0]]
    distinct_filings = {r["filing_date"] for r in same_period}
    chosen = dict(matches[0])
    chosen["status"] = "ok"
    chosen["reason"] = ""
    chosen["age_days"] = (refresh_date - chosen["report_date"]).days
    chosen["revision_applied"] = len(distinct_filings) > 1 or str(chosen.get("form", "")).endswith("/A")
    chosen["same_day_used"] = chosen["filing_date"] == refresh_date
    return chosen


def select_sponsor_daily_observation(
    df: pd.DataFrame,
    target_date: date,
    refresh_date: date,
    max_lag_sessions: int = 5,
    prior_session_fn=None,
) -> dict:
    """Select daily sponsor shares on ``target_date`` (strictly before ``refresh_date``).

    Flags ``publication_time_unverified=True`` because downloadable sponsor time series
    lack immutable per-row release timestamps.
    """
    if df is None or df.empty:
        return {"status": "unknown", "reason": "no_sponsor_history"}

    causal = df[df["date"] < refresh_date].copy()
    if causal.empty:
        return {"status": "unknown", "reason": "future_or_same_day_filing"}

    # Build candidate session dates from target_date backwards
    candidates = [target_date]
    cur = target_date
    for _ in range(max_lag_sessions):
        cur = prior_session_fn(cur) if prior_session_fn is not None else date.fromordinal(cur.toordinal() - 1)
        candidates.append(cur)

    for lag_idx, d in enumerate(candidates):
        rows = causal[causal["date"] == d]
        if rows.empty:
            continue
        distinct_shares = {round(float(x), 6) for x in rows["shares"]}
        if len(distinct_shares) != 1:
            return {"status": "unknown", "reason": "duplicate_or_revised_conflict"}
        row = rows.iloc[0]
        return {
            "status": "ok",
            "reason": "",
            "date": d,
            "shares": float(row["shares"]),
            "nav": float(row["nav"]) if "nav" in row and pd.notna(row["nav"]) else None,
            "net_assets": float(row["net_assets"]) if "net_assets" in row and pd.notna(row["net_assets"]) else None,
            "lag_sessions": lag_idx,
            "age_days": (refresh_date - d).days,
            "exploratory": True,
            "publication_time_unverified": True,
        }

    # Distinguish stale older rows vs complete absence
    if (causal["date"] < target_date).any():
        return {"status": "unknown", "reason": "stale_units"}
    return {"status": "unknown", "reason": "future_or_same_day_filing"}


def resolve_compatible_cap(
    shares: float | None,
    shares_split_basis: str,
    shares_date: date | None,
    price: float | None,
    price_volume: float | None,
    price_split_basis: str,
    split_events: list[dict],
    t2_date: date,
    cache_horizon: date = date(2026, 12, 15),
    floor: float = FLOOR_DOLLARS,
) -> dict:
    """Align share count and t-2 close to the as-traded raw t-2 basis and apply inclusive floor.

    ``split_events`` holds dicts ``{"ex_date": date, "ratio": float, "verified": bool}``
    where ``ratio = new_shares / old_shares`` (e.g., ``3.0`` for a 3-for-1 forward split).
    """
    if shares is None or shares <= 0 or shares_date is None:
        return {"status": "unknown", "reason": "missing_shares", "cap": None, "passes": None}
    if price is None or price <= 0 or price_volume is None or price_volume <= 0:
        return {"status": "unknown", "reason": "missing_price", "cap": None, "passes": None}
    if shares_split_basis == "unknown" or price_split_basis == "unknown":
        return {"status": "unknown", "reason": "unresolved_split", "cap": None, "passes": None}
    for ev in split_events:
        if not ev.get("verified", False) or ev.get("ratio", 0) <= 0:
            return {"status": "unknown", "reason": "unresolved_split", "cap": None, "passes": None}

    # 1. Align shares to t2_date as-traded basis
    shares_aligned = float(shares)
    if shares_split_basis == "as_of_measurement":
        for ev in split_events:
            ex = ev["ex_date"]
            if shares_date < ex <= t2_date:
                shares_aligned *= float(ev["ratio"])
            elif t2_date < ex <= shares_date:
                shares_aligned /= float(ev["ratio"])
    elif shares_split_basis == "adjusted_post_horizon":
        for ev in split_events:
            ex = ev["ex_date"]
            if t2_date < ex <= cache_horizon:
                shares_aligned /= float(ev["ratio"])
    elif shares_split_basis != "raw_t2":
        return {"status": "unknown", "reason": "unresolved_split", "cap": None, "passes": None}

    # 2. Align price to t2_date as-traded raw basis
    price_aligned = float(price)
    if price_split_basis == "adjusted_post_horizon":
        for ev in split_events:
            ex = ev["ex_date"]
            if t2_date < ex <= cache_horizon:
                price_aligned *= float(ev["ratio"])
    elif price_split_basis != "raw_t2":
        return {"status": "unknown", "reason": "unresolved_split", "cap": None, "passes": None}

    cap = shares_aligned * price_aligned
    return {
        "status": "ok",
        "reason": "",
        "shares_aligned": shares_aligned,
        "price_aligned": price_aligned,
        "cap": cap,
        "passes": evaluate_floor(cap, floor=floor),
    }


def evaluate_floor(cap: float | None, floor: float = FLOOR_DOLLARS) -> bool | None:
    """Inclusive scanner market-cap floor check (``cap >= floor``)."""
    if cap is None:
        return None
    return bool(cap >= floor)
