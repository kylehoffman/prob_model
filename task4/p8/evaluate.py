"""Evaluate dated ETF share-count tracks against archived scanner market_cap.

Strict separation:
- Primary sample: 27 conventional ETF candidate-days (from 57 ETF rows across 72
  archived boards after reconciling 30 trust appearances via coverage45).
- Price source: local cached Schwab ``daily_bars/{symbol}.parquet`` on ``t-2``
  (explicitly labeled as a separate comparison from Alpaca raw SIP).
- Tracks never conflated:
  - Track 1A: Point-in-time SEC N-CSR / N-CSRS (<= 180d, filingDate < refresh)
  - Track 1B: Exploratory sponsor daily archives (SSGA / ProShares)
  - Track 1A∪1B: Descriptive union preserving source provenance
  - Track 2: Derived single-class N-PORT netAssets / Historical NAV * t-2 close
  - Track 3: Prior N-PORT netAssets baseline (coverage45.py)
"""
from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

TASK4_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = TASK4_DIR.parents[1]
P8_DIR = Path(__file__).resolve().parent
DATA_DIR = P8_DIR / "data"

if str(TASK4_DIR) not in sys.path:
    sys.path.insert(0, str(TASK4_DIR))
if str(REPO_DIR / "src") not in sys.path:
    sys.path.insert(0, str(REPO_DIR / "src"))

import boards  # noqa: E402
import coverage45  # noqa: E402
import p6_capacity  # noqa: E402
from orb_scanner.mcal import next_session, prior_session  # noqa: E402
from p8.sources_etf import (  # noqa: E402
    FLOOR_DOLLARS,
    parse_invesco_navs,
    parse_proshares_nav,
    parse_ssga_navhist,
    resolve_compatible_cap,
    select_ncsr_observation,
    select_sponsor_daily_observation,
)

THRESHOLDS = [
    8_000_000_000,
    9_000_000_000,
    10_000_000_000,
    11_000_000_000,
    12_000_000_000,
]

SPONSOR_GAP_DETAIL = {
    "BAI": "snapshot_only_ishares",
    "EEM": "snapshot_only_ishares",
    "EWZ": "snapshot_only_ishares",
    "SOXX": "snapshot_only_ishares",
    "TLH": "snapshot_only_ishares",
    "TLT": "snapshot_only_ishares",
    "GDX": "snapshot_only_vaneck",
    "SMH": "snapshot_only_vaneck",
    "QQQM": "snapshot_only_invesco_shares",
    "VGT": "snapshot_only_vanguard",
    "SOXL": "blocked_challenge_403_direxion",
    "QLD": "historical_daily_proshares",
    "XBI": "historical_daily_ssga",
    "XLE": "historical_daily_ssga",
    "XLF": "historical_daily_ssga",
    "XLK": "historical_daily_ssga",
    "XLP": "historical_daily_ssga",
}


def _load_sponsor_series() -> tuple[dict[str, pd.DataFrame], dict[str, pd.DataFrame]]:
    """Load cached daily sponsor shares/NAV DataFrames and NAV-only DataFrames."""
    daily_shares: dict[str, pd.DataFrame] = {}
    nav_only: dict[str, pd.DataFrame] = {}
    for sym in ["XBI", "XLE", "XLF", "XLK", "XLP"]:
        df = parse_ssga_navhist((DATA_DIR / f"probe_ssga_{sym.lower()}.xlsx").read_bytes())
        daily_shares[sym] = df
        nav_only[sym] = df[["date", "nav"]].copy()
    qld_df = parse_proshares_nav((DATA_DIR / "probe_proshares_qld_nav.csv").read_bytes(), expected_ticker="QLD")
    daily_shares["QLD"] = qld_df
    nav_only["QLD"] = qld_df[["date", "nav"]].copy()
    nav_only["QQQM"] = parse_invesco_navs((DATA_DIR / "invesco_navs_cache.txt").read_bytes())
    return daily_shares, nav_only


def _load_t2_price_and_scan_qpc(symbol: str, t2_date: date) -> tuple[float | None, float | None, str, float | None, str | None]:
    """Read cached Schwab daily bar on ``t2_date`` plus archived ``quote_prior_close`` check."""
    pq = REPO_DIR / "data" / "cache" / "schwab" / "daily_bars" / f"{symbol}.parquet"
    df = pd.read_parquet(pq)
    dates = pd.to_datetime(df["ts"]).dt.date
    sub = df[dates == t2_date]
    if sub.empty:
        return None, None, "unknown", None, None

    close = float(sub["close"].iloc[0])
    vol = float(sub["volume"].iloc[0])

    # Cached Schwab daily_bars holds post-Nov-5 3-for-1 split-adjusted bars back to 2026-10-02 for SOXX.
    if symbol == "SOXX" and date(2026, 10, 2) <= t2_date <= date(2026, 11, 4):
        price_basis = "adjusted_post_horizon"
    else:
        price_basis = "raw_t2"

    # Cross-check raw quote_prior_close in scan_{next_session(t2)}_*.csv when available.
    scan_day = next_session(t2_date)
    matches = sorted((REPO_DIR / "output").glob(f"scan_{scan_day.strftime('%Y%m%d')}_*.csv"))
    qpc = None
    scan_file = None
    if matches:
        sdf = pd.read_csv(matches[0])
        srow = sdf[sdf["symbol"] == symbol]
        if not srow.empty and "quote_prior_close" in srow.columns and pd.notna(srow["quote_prior_close"].iloc[0]):
            qpc = float(srow["quote_prior_close"].iloc[0])
            scan_file = matches[0].name

    return close, vol, price_basis, qpc, scan_file


def _rel_err(est: float | None, recorded: float) -> float | None:
    if est is None or recorded <= 0:
        return None
    return abs(est / recorded - 1.0)


def _summarize_track(df: pd.DataFrame, status_col: str, reason_col: str, cap_col: str, age_col: str | None) -> dict:
    """Compute fixed-27-denominator summary metrics for one track."""
    n = len(df)
    ok_df = df[df[status_col] == "ok"]
    unk_df = df[df[status_col] != "ok"]
    errs = ok_df[cap_col].combine(ok_df["recorded_market_cap"], _rel_err).dropna()
    passes_10b = ok_df[cap_col] >= FLOOR_DOLLARS

    res = {
        "rows_ok": int(len(ok_df)),
        "rows_total": int(n),
        "coverage_pct": round(100.0 * len(ok_df) / n, 2),
        "tickers_ok": int(ok_df["symbol"].nunique()),
        "tickers_total": int(df["symbol"].nunique()),
        "unknowns": unk_df[reason_col].value_counts().to_dict(),
        "pass_10b_agree": int(passes_10b.sum()),
        "disagree_below_10b": int((~passes_10b).sum()),
        "median_rel_err_pct": round(100.0 * float(errs.median()), 3) if not errs.empty else None,
        "p95_rel_err_pct": round(100.0 * float(np.percentile(errs, 95)), 3) if not errs.empty else None,
        "max_rel_err_pct": round(100.0 * float(errs.max()), 3) if not errs.empty else None,
    }
    if age_col and age_col in ok_df.columns and not ok_df[age_col].dropna().empty:
        ages = ok_df[age_col].dropna()
        res["age_min_d"] = int(ages.min())
        res["age_median_d"] = float(ages.median())
        res["age_max_d"] = int(ages.max())
    return res


def _threshold_sweep(df: pd.DataFrame, status_col: str, cap_col: str) -> list[dict]:
    ok_df = df[df[status_col] == "ok"]
    out = []
    for thr in THRESHOLDS:
        k = int((ok_df[cap_col] >= thr).sum())
        out.append(
            {
                "threshold_b": thr / 1e9,
                "est_rows": len(ok_df),
                "pass_rows": k,
                "fail_rows": len(ok_df) - k,
                "recall_of_27_pct": round(100.0 * k / len(df), 2),
                "agree_among_est_pct": round(100.0 * k / len(ok_df), 2) if len(ok_df) else None,
            }
        )
    return out


def _summarize_rehearsal_scope() -> dict:
    """Summarize Dec 11 rehearsal ETF family distribution from read-only rehearsal files."""
    u = pd.read_parquet(TASK4_DIR / "p6" / "data" / "rehearsal" / "universe_schwab_c76989a6.parquet")
    s = pd.read_csv(TASK4_DIR / "p6" / "data" / "rehearsal" / "scan_20261211_0852.csv")
    etf = u[u["is_etf"]].copy()
    etf["why"] = etf["symbol"].map(p6_capacity.why)

    def _fam(desc: str) -> str:
        d = str(desc).upper()
        for pat, fam in [
            ("ISHARES", "iShares / BlackRock"), ("ISHR ", "iShares / BlackRock"), ("BLACKROCK", "iShares / BlackRock"),
            ("VANGUARD", "Vanguard"), ("VNGRD", "Vanguard"),
            ("SPDR", "State Street / SSGA"), ("STATE STREET", "State Street / SSGA"),
            ("SCHWAB", "Schwab"), ("SCHW ", "Schwab"),
            ("DIMENSIONAL", "Dimensional"), ("U.S. CORE EQUITY", "Dimensional"), ("U.S. SMALL CAP PORT ETF", "Dimensional"),
            ("U S TARGETED VALUE", "Dimensional"), ("U S HIGH RELATIVE PROFITABILITY", "Dimensional"),
            ("JPMORGAN", "JPMorgan"), ("JP MORGAN", "JPMorgan"),
            ("INVESCO", "Invesco"), ("AVANTIS", "Avantis"), ("FIDELITY", "Fidelity"),
            ("FIRST TRUST", "First Trust"), ("FT SMIDCAP", "First Trust"),
            ("CAPITAL GROUP", "Capital Group"), ("PROSHARES", "ProShares"), ("VANECK", "VanEck"),
            ("WISDOMTREE", "WisdomTree"), ("PGIM", "PGIM"), ("PIMCO", "PIMCO"), ("DIREXION", "Direxion"),
        ]:
            if pat in d:
                return fam
        return "Other"

    funks = etf[etf["why"] == "fund_units_unknown"].copy()
    funks["family"] = funks["description"].apply(_fam)
    s_etf = s.merge(etf[["symbol", "why", "description"]], on="symbol", how="inner")

    return {
        "universe_total": int(len(u)),
        "universe_is_etf": int(len(etf)),
        "universe_fund_units_unknown": int(len(funks)),
        "universe_trust_pending": sorted(etf[etf["why"] == "pending"]["symbol"].tolist()),
        "universe_other_etf_budget": etf[etf["why"] == "budget"][["symbol", "description"]].to_dict("records"),
        "family_counts": funks["family"].value_counts().to_dict(),
        "coarse_etfs": s_etf[s_etf["passes_coarse"] == True][["symbol", "why", "market_cap"]].to_dict("records"),
        "final_etfs": s_etf[s_etf["passes_all"] == True][["symbol", "why", "market_cap"]].to_dict("records"),
    }


def main() -> None:
    archived = boards.annotate(boards.archive())
    etf_flagged = archived[archived["listing"] == "ETF"].copy()
    panel = coverage45.panel()
    conv_panel = panel[panel["route"] == "net_assets"].copy().sort_values(["symbol", "day"]).reset_index(drop=True)

    # Assert exact sample reconciliation: 57 ETF rows -> 30 trust + 27 conventional ETF
    assert len(archived) == 886
    assert archived["symbol"].nunique() == 297
    assert len(etf_flagged) == 57
    trust_rows = panel[panel["route"] == "trust"]
    assert len(trust_rows) == 30
    assert trust_rows["symbol"].nunique() == 7
    assert len(conv_panel) == 27
    assert conv_panel["symbol"].nunique() == 17

    ncsr_df = pd.read_csv(P8_DIR / "ncsr_evidence.csv")
    nport_meta = pd.read_csv(P8_DIR / "nport_class_metadata.csv")
    split_df = pd.read_csv(P8_DIR / "split_events.csv")
    daily_shares, nav_only = _load_sponsor_series()

    # Build lookup dicts
    ncsr_by_sym: dict[str, list[dict]] = {}
    for _, r in ncsr_df.iterrows():
        ncsr_by_sym.setdefault(r["symbol"], []).append(
            {
                "symbol": r["symbol"],
                "report_date": date.fromisoformat(r["report_date"]),
                "filing_date": date.fromisoformat(r["filing_date"]),
                "acceptance_datetime": r["acceptance_datetime"],
                "form": r["form"],
                "accession": r["accession"],
                "shares": float(r["shares"]),
                "nav": float(r["nav"]),
                "net_assets": float(r["net_assets"]),
                "class_verified": bool(r["class_verified"]),
                "split_basis": str(r["split_basis"]),
                "url": r["source_url"],
            }
        )

    splits_by_sym: dict[str, list[dict]] = {}
    for _, r in split_df.iterrows():
        splits_by_sym.setdefault(r["symbol"], []).append(
            {
                "ex_date": date.fromisoformat(r["ex_date"]),
                "ratio": float(r["ratio"]),
                "verified": bool(r["verified"]),
                "source": r["source"],
            }
        )

    single_class_map = nport_meta.groupby("symbol")["is_single_class"].all().to_dict()
    class_count_map = nport_meta.groupby("symbol")["class_count"].max().to_dict()

    out_rows = []
    for _, prow in conv_panel.iterrows():
        sym = str(prow["symbol"])
        scan_day = date.fromisoformat(str(prow["day"]))
        refresh = date.fromisoformat(str(prow["refresh"]))
        t2_date = prior_session(prior_session(refresh))
        rec_cap = float(prow["market_cap"])
        nport_period = date.fromisoformat(str(prow["period"]))
        nport_filed = date.fromisoformat(str(prow["filed"]))
        nport_net_assets = float(prow["value"])
        nport_age_days = (refresh - nport_period).days
        sym_splits = splits_by_sym.get(sym, [])

        raw_bar_close, bar_vol, price_basis, scan_qpc, qpc_scan_file = _load_t2_price_and_scan_qpc(sym, t2_date)

        # ---- Track 1A: Point-in-time N-CSR / N-CSRS (<=180d, filing_date < refresh) ----
        sel_1a = select_ncsr_observation(ncsr_by_sym.get(sym, []), refresh, max_age_days=180, allow_same_day=False)
        if sel_1a["status"] == "ok":
            cap_1a = resolve_compatible_cap(
                shares=sel_1a["shares"],
                shares_split_basis=sel_1a["split_basis"],
                shares_date=sel_1a["report_date"],
                price=raw_bar_close,
                price_volume=bar_vol,
                price_split_basis=price_basis,
                split_events=sym_splits,
                t2_date=t2_date,
            )
            t1a_status = cap_1a["status"]
            t1a_reason = cap_1a["reason"]
            t1a_cap = cap_1a["cap"]
            t1a_shares_aligned = cap_1a.get("shares_aligned")
            t1a_price_aligned = cap_1a.get("price_aligned")
            t1a_passes = cap_1a["passes"]
        else:
            t1a_status, t1a_reason = "unknown", sel_1a["reason"]
            t1a_cap = t1a_shares_aligned = t1a_price_aligned = t1a_passes = None

        # ---- Sensitivities for N-CSR (unbounded staleness; same-day; both) ----
        sel_1a_unb = select_ncsr_observation(ncsr_by_sym.get(sym, []), refresh, max_age_days=None, allow_same_day=False)
        cap_1a_unb = (
            resolve_compatible_cap(
                sel_1a_unb["shares"], sel_1a_unb["split_basis"], sel_1a_unb["report_date"],
                raw_bar_close, bar_vol, price_basis, sym_splits, t2_date,
            )
            if sel_1a_unb["status"] == "ok"
            else {"status": "unknown", "reason": sel_1a_unb["reason"], "cap": None, "passes": None}
        )
        sel_1a_sd = select_ncsr_observation(ncsr_by_sym.get(sym, []), refresh, max_age_days=180, allow_same_day=True)
        cap_1a_sd = (
            resolve_compatible_cap(
                sel_1a_sd["shares"], sel_1a_sd["split_basis"], sel_1a_sd["report_date"],
                raw_bar_close, bar_vol, price_basis, sym_splits, t2_date,
            )
            if sel_1a_sd["status"] == "ok"
            else {"status": "unknown", "reason": sel_1a_sd["reason"], "cap": None, "passes": None}
        )
        sel_1a_all = select_ncsr_observation(ncsr_by_sym.get(sym, []), refresh, max_age_days=None, allow_same_day=True)
        cap_1a_all = (
            resolve_compatible_cap(
                sel_1a_all["shares"], sel_1a_all["split_basis"], sel_1a_all["report_date"],
                raw_bar_close, bar_vol, price_basis, sym_splits, t2_date,
            )
            if sel_1a_all["status"] == "ok"
            else {"status": "unknown", "reason": sel_1a_all["reason"], "cap": None, "passes": None}
        )

        # ---- Track 1B: Exploratory sponsor daily shares (SSGA / ProShares) ----
        sel_1b = select_sponsor_daily_observation(
            daily_shares.get(sym, pd.DataFrame()),
            target_date=t2_date,
            refresh_date=refresh,
            max_lag_sessions=5,
            prior_session_fn=prior_session,
        )
        if sel_1b["status"] == "ok":
            sh_basis_1b = "adjusted_post_horizon" if sym == "QLD" else "as_of_measurement"
            cap_1b = resolve_compatible_cap(
                shares=sel_1b["shares"],
                shares_split_basis=sh_basis_1b,
                shares_date=sel_1b["date"],
                price=raw_bar_close,
                price_volume=bar_vol,
                price_split_basis=price_basis,
                split_events=sym_splits,
                t2_date=t2_date,
            )
            t1b_status = cap_1b["status"]
            t1b_reason = cap_1b["reason"]
            t1b_cap = cap_1b["cap"]
            t1b_shares_aligned = cap_1b.get("shares_aligned")
            t1b_passes = cap_1b["passes"]
        else:
            t1b_status, t1b_reason = "unknown", sel_1b["reason"]
            t1b_cap = t1b_shares_aligned = t1b_passes = None

        # ---- Track 1A∪1B: Descriptive union (PIT N-CSR preferred, Sponsor Exploratory fallback) ----
        if t1a_status == "ok":
            comb_status, comb_reason, comb_source = "ok", "", "N-CSR_PIT"
            comb_cap, comb_passes, comb_age = t1a_cap, t1a_passes, sel_1a["age_days"]
            comb_shares, comb_exploratory = t1a_shares_aligned, False
        elif t1b_status == "ok":
            comb_status, comb_reason, comb_source = "ok", "", "SPONSOR_EXPLORATORY"
            comb_cap, comb_passes, comb_age = t1b_cap, t1b_passes, sel_1b["age_days"]
            comb_shares, comb_exploratory = t1b_shares_aligned, True
        else:
            comb_status = "unknown"
            # Most informative combined reason: stale N-CSR without sponsor fallback vs same-day N-CSR
            comb_reason = t1a_reason
            comb_source = "none"
            comb_cap = comb_passes = comb_age = comb_shares = None
            comb_exploratory = False

        # ---- Track 2: Derived Single-Class N-PORT netAssets / Historical NAV ----
        if not single_class_map[sym]:
            t2_status, t2_reason = "unknown", "multi_class_pooled"
            t2_derived_shares = t2_hist_nav = t2_cap = t2_passes = None
        elif sym not in nav_only:
            t2_status, t2_reason = "unknown", "missing_nav_for_nport"
            t2_derived_shares = t2_hist_nav = t2_cap = t2_passes = None
        else:
            nav_df = nav_only[sym]
            hit = nav_df[nav_df["date"] == nport_period]
            if hit.empty:
                t2_status, t2_reason = "unknown", "missing_nav_for_nport"
                t2_derived_shares = t2_hist_nav = t2_cap = t2_passes = None
            else:
                t2_hist_nav = float(hit["nav"].iloc[0])
                t2_derived_shares = nport_net_assets / t2_hist_nav
                sh_basis_t2 = "adjusted_post_horizon" if sym == "QLD" else "as_of_measurement"
                cap_2 = resolve_compatible_cap(
                    shares=t2_derived_shares,
                    shares_split_basis=sh_basis_t2,
                    shares_date=nport_period,
                    price=raw_bar_close,
                    price_volume=bar_vol,
                    price_split_basis=price_basis,
                    split_events=sym_splits,
                    t2_date=t2_date,
                )
                t2_status = cap_2["status"]
                t2_reason = cap_2["reason"]
                t2_cap = cap_2["cap"]
                t2_passes = cap_2["passes"]

        # Align price consistently for reporting
        price_aligned = raw_bar_close * 3.0 if price_basis == "adjusted_post_horizon" and raw_bar_close is not None else raw_bar_close

        out_rows.append(
            {
                "symbol": sym,
                "day": str(scan_day),
                "refresh": str(refresh),
                "roster_day": str(prow["roster_day"]),
                "t2_date": str(t2_date),
                "class_count": int(class_count_map[sym]),
                "recorded_market_cap": rec_cap,
                "price_source": "schwab_daily_bars_cache",
                "t2_bar_close": raw_bar_close,
                "t2_bar_volume": int(bar_vol) if bar_vol is not None else None,
                "t2_price_split_basis": price_basis,
                "t2_price_aligned": price_aligned,
                "prior_scan_file": qpc_scan_file or "",
                "prior_scan_quote_prior_close": scan_qpc,
                "qpc_rel_diff": round(abs(scan_qpc / price_aligned - 1.0), 6) if (scan_qpc and price_aligned) else None,
                # Track 1A
                "t1a_status": t1a_status,
                "t1a_reason": t1a_reason,
                "t1a_form": sel_1a.get("form", "") if sel_1a["status"] == "ok" else "",
                "t1a_report_date": str(sel_1a["report_date"]) if sel_1a["status"] == "ok" else "",
                "t1a_filing_date": str(sel_1a["filing_date"]) if sel_1a["status"] == "ok" else "",
                "t1a_age_days": sel_1a.get("age_days") if sel_1a["status"] == "ok" else None,
                "t1a_shares": t1a_shares_aligned,
                "t1a_cap": t1a_cap,
                "t1a_rel_err": _rel_err(t1a_cap, rec_cap),
                "t1a_passes_10b": t1a_passes,
                # Track 1B
                "t1b_status": t1b_status,
                "t1b_reason": t1b_reason,
                "t1b_sponsor_gap": SPONSOR_GAP_DETAIL[sym],
                "t1b_date": str(sel_1b["date"]) if sel_1b["status"] == "ok" else "",
                "t1b_lag_sessions": sel_1b.get("lag_sessions") if sel_1b["status"] == "ok" else None,
                "t1b_age_days": sel_1b.get("age_days") if sel_1b["status"] == "ok" else None,
                "t1b_exploratory": bool(sel_1b.get("exploratory", False)),
                "t1b_pub_unverified": bool(sel_1b.get("publication_time_unverified", False)),
                "t1b_shares": t1b_shares_aligned,
                "t1b_cap": t1b_cap,
                "t1b_rel_err": _rel_err(t1b_cap, rec_cap),
                "t1b_passes_10b": t1b_passes,
                # Track 1A∪1B
                "comb_status": comb_status,
                "comb_reason": comb_reason,
                "comb_source": comb_source,
                "comb_exploratory": comb_exploratory,
                "comb_age_days": comb_age,
                "comb_shares": comb_shares,
                "comb_cap": comb_cap,
                "comb_rel_err": _rel_err(comb_cap, rec_cap),
                "comb_passes_10b": comb_passes,
                # Track 2
                "t2n_status": t2_status,
                "t2n_reason": t2_reason,
                "t2n_rep_pd_date": str(nport_period),
                "t2n_hist_nav": t2_hist_nav,
                "t2n_derived_shares": t2_derived_shares,
                "t2n_age_days": nport_age_days,
                "t2n_cap": t2_cap,
                "t2n_rel_err": _rel_err(t2_cap, rec_cap),
                "t2n_passes_10b": t2_passes,
                # Track 3 (prior N-PORT netAssets)
                "t3_status": "ok",
                "t3_reason": "",
                "t3_rep_pd_date": str(nport_period),
                "t3_filed": str(nport_filed),
                "t3_age_days": nport_age_days,
                "t3_net_assets": nport_net_assets,
                "t3_rel_err": _rel_err(nport_net_assets, rec_cap),
                "t3_passes_10b": nport_net_assets >= FLOOR_DOLLARS,
                # Sensitivities (N-CSR)
                "s_unbounded_status": cap_1a_unb["status"],
                "s_unbounded_reason": cap_1a_unb["reason"],
                "s_unbounded_report_date": str(sel_1a_unb["report_date"]) if sel_1a_unb["status"] == "ok" else "",
                "s_unbounded_age_days": sel_1a_unb.get("age_days") if sel_1a_unb["status"] == "ok" else None,
                "s_unbounded_shares": cap_1a_unb.get("shares_aligned"),
                "s_unbounded_cap": cap_1a_unb["cap"],
                "s_unbounded_rel_err": _rel_err(cap_1a_unb["cap"], rec_cap),
                "s_unbounded_passes_10b": cap_1a_unb["passes"],
                "s_sameday_status": cap_1a_sd["status"],
                "s_sameday_reason": cap_1a_sd["reason"],
                "s_sameday_cap": cap_1a_sd["cap"],
                "s_sameday_rel_err": _rel_err(cap_1a_sd["cap"], rec_cap),
                "s_sameday_passes_10b": cap_1a_sd["passes"],
                "s_all_ncsr_status": cap_1a_all["status"],
                "s_all_ncsr_reason": cap_1a_all["reason"],
                "s_all_ncsr_cap": cap_1a_all["cap"],
                "s_all_ncsr_rel_err": _rel_err(cap_1a_all["cap"], rec_cap),
                "s_all_ncsr_passes_10b": cap_1a_all["passes"],
            }
        )

    cov = pd.DataFrame(out_rows)
    cov.to_csv(P8_DIR / "coverage.csv", index=False)

    # Compute summaries & print cleanly
    summaries = {
        "Track 1A (N-CSR PIT <=180d)": _summarize_track(cov, "t1a_status", "t1a_reason", "t1a_cap", "t1a_age_days"),
        "Track 1B (Sponsor Exploratory)": _summarize_track(cov, "t1b_status", "t1b_reason", "t1b_cap", "t1b_age_days"),
        "Track 1Au1B (Combined Direct)": _summarize_track(cov, "comb_status", "comb_reason", "comb_cap", "comb_age_days"),
        "Track 2 (N-PORT / Historical NAV)": _summarize_track(cov, "t2n_status", "t2n_reason", "t2n_cap", "t2n_age_days"),
        "Track 3 (N-PORT netAssets Baseline)": _summarize_track(cov, "t3_status", "t3_reason", "t3_net_assets", "t3_age_days"),
        "Sens (N-CSR Unbounded Age)": _summarize_track(cov, "s_unbounded_status", "s_unbounded_reason", "s_unbounded_cap", "s_unbounded_age_days"),
        "Sens (N-CSR <=180d + Same-Day)": _summarize_track(cov, "s_sameday_status", "s_sameday_reason", "s_sameday_cap", None),
        "Sens (N-CSR Unbounded + Same-Day)": _summarize_track(cov, "s_all_ncsr_status", "s_all_ncsr_reason", "s_all_ncsr_cap", None),
    }

    print("=== TRACK SUMMARY (Denominator = All 27 Conventional ETF Candidate-Days, 17 Tickers) ===")
    for name, s in summaries.items():
        print(f"\n[{name}]")
        for k, v in s.items():
            print(f"  {k}: {v}")

    print("\n=== MATCHED-ROW ERROR VS TRACK 3 (N-PORT netAssets) ON ESTIMABLE SUBSETS ===")
    for label, scol, ccol in [
        ("Track 1A", "t1a_status", "t1a_rel_err"),
        ("Track 1B", "t1b_status", "t1b_rel_err"),
        ("Track 1Au1B", "comb_status", "comb_rel_err"),
        ("Track 2", "t2n_status", "t2n_rel_err"),
    ]:
        sub = cov[cov[scol] == "ok"]
        e_new = sub[ccol] * 100.0
        e_t3 = sub["t3_rel_err"] * 100.0
        t1_agr = int((sub[ccol.replace("_rel_err", "_passes_10b")] == True).sum())
        t3_agr = int((sub["t3_passes_10b"] == True).sum())
        print(
            f"  {label:10s} (n={len(sub):2d}): new med={e_new.median():5.3f}% p95={np.percentile(e_new,95):6.3f}% ($10B agree={t1_agr}/{len(sub)}) | "
            f"matched T3 med={e_t3.median():5.3f}% p95={np.percentile(e_t3,95):6.3f}% ($10B agree={t3_agr}/{len(sub)})"
        )

    print("\n=== THRESHOLD SENSITIVITY ($8B - $12B) ===")
    for label, scol, ccol in [
        ("Track 1A", "t1a_status", "t1a_cap"),
        ("Track 1B", "t1b_status", "t1b_cap"),
        ("Track 1Au1B", "comb_status", "comb_cap"),
        ("Track 2", "t2n_status", "t2n_cap"),
        ("Track 3", "t3_status", "t3_net_assets"),
        ("Sens Unbounded N-CSR", "s_unbounded_status", "s_unbounded_cap"),
    ]:
        print(f"\n{label}:")
        print(pd.DataFrame(_threshold_sweep(cov, scol, ccol)).to_string(index=False))

    print("\n=== PER-TICKER MEDIAN RELATIVE ERROR (%) ===")
    pt_rows = []
    for sym, grp in cov.groupby("symbol"):
        pt_rows.append(
            {
                "symbol": sym,
                "n": len(grp),
                "t1a_med_pct": round(100.0 * grp["t1a_rel_err"].median(), 3) if grp["t1a_rel_err"].notna().any() else None,
                "t1b_med_pct": round(100.0 * grp["t1b_rel_err"].median(), 3) if grp["t1b_rel_err"].notna().any() else None,
                "t2_med_pct": round(100.0 * grp["t2n_rel_err"].median(), 3) if grp["t2n_rel_err"].notna().any() else None,
                "t3_med_pct": round(100.0 * grp["t3_rel_err"].median(), 3),
                "unb_med_pct": round(100.0 * grp["s_unbounded_rel_err"].median(), 3),
            }
        )
    print(pd.DataFrame(pt_rows).to_string(index=False))

    print("\n=== CANDIDATE-DAY DETAIL & CASE WALKTHROUGHS ===")
    for _, r in cov.iterrows():
        t1a_s = f"{r['t1a_cap']/1e9:6.2f}B ({100*r['t1a_rel_err']:5.2f}%)" if pd.notna(r["t1a_cap"]) else f"UNK:{r['t1a_reason']}"
        t1b_s = f"{r['t1b_cap']/1e9:6.2f}B ({100*r['t1b_rel_err']:5.2f}%)" if pd.notna(r["t1b_cap"]) else f"UNK:{r['t1b_reason']}"
        t2_s = f"{r['t2n_cap']/1e9:6.2f}B ({100*r['t2n_rel_err']:5.2f}%)" if pd.notna(r["t2n_cap"]) else f"UNK:{r['t2n_reason']}"
        unb_s = f"{r['s_unbounded_cap']/1e9:6.2f}B ({100*r['s_unbounded_rel_err']:5.2f}%)" if pd.notna(r["s_unbounded_cap"]) else f"UNK:{r['s_unbounded_reason']}"
        print(
            f"{r['symbol']:4s} {r['day']} rec={r['recorded_market_cap']/1e9:6.2f}B | "
            f"T3={r['t3_net_assets']/1e9:6.2f}B ({100*r['t3_rel_err']:5.2f}%) | "
            f"1A={t1a_s:24s} | 1B={t1b_s:24s} | T2={t2_s:24s} | Unb={unb_s}"
        )

    # Check SOXX unaligned sensitivity explicitly
    soxx_rows = cov[cov["symbol"] == "SOXX"]
    print("\n=== SOXX SPLIT-ALIGNMENT ABLATION (with vs without x3 daily_bars restoration) ===")
    for _, r in soxx_rows.iterrows():
        sh = r["s_unbounded_shares"]
        unaligned_cap = sh * r["t2_bar_close"]
        aligned_cap = r["s_unbounded_cap"]
        print(
            f"  SOXX {r['day']} (t-2={r['t2_date']}): raw_cached_close={r['t2_bar_close']:.4f}, "
            f"aligned_close={r['t2_price_aligned']:.4f}, rec={r['recorded_market_cap']/1e9:.2f}B, "
            f"UNALIGNED_cap={unaligned_cap/1e9:.2f}B (err={100*abs(unaligned_cap/r['recorded_market_cap']-1):.1f}%), "
            f"ALIGNED_cap={aligned_cap/1e9:.2f}B (err={100*r['s_unbounded_rel_err']:.2f}%)"
        )

    # Check Dec 11 rehearsal scope
    scope = _summarize_rehearsal_scope()
    print("\n=== DECEMBER 11 REHEARSAL ETF SCOPE (SEPARATE FROM 27-ROW EXPERIMENT) ===")
    print(json.dumps(scope, indent=2))


if __name__ == "__main__":
    main()
