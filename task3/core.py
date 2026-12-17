"""Core bar-proxy event extraction, causal features, and price-touch outcomes for Task 3."""
from __future__ import annotations

import datetime as dt
import math
from decimal import Decimal
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ET = ZoneInfo("America/New_York")

CLASS_NAMES = ("target", "stop", "unresolved")
TARGET_CLASS = 0
STOP_CLASS = 1
UNRESOLVED_CLASS = 2

FEATURE_COLS_TS = ("seconds_left", "side")
FEATURE_COLS_FULL = (
    "seconds_left",
    "side",
    "or_atr",
    "vwap_distance",
    "range3_r",
    "move3_r",
    "vol_proxy",
)


def _dec(val: Any) -> Decimal:
    return Decimal(str(val))


def _elapsed_bucket(decision_time: dt.time) -> str:
    if decision_time < dt.time(9, 40):
        return "[09:35,09:40)"
    if decision_time < dt.time(10, 0):
        return "[09:40,10:00)"
    return "[10:00,10:30)"


def validate_or_and_prepare(
    day: dt.date,
    g: pd.DataFrame | None,
    atr: float,
) -> tuple[str, dict[dt.datetime, Any] | None, float, float, Decimal]:
    """Validate scan ATR, 09:30-09:35 OR bars, and return indexed minute map."""
    if g is None or not (atr > 0) or not math.isfinite(atr):
        return "no_bars_or_atr", None, math.nan, math.nan, Decimal("0")

    minutes = g.sort_values("ts").set_index("ts")
    tz = minutes.index.tz or ET
    or_start = dt.datetime.combine(day, dt.time(9, 30), tzinfo=tz)
    or_times = [or_start + dt.timedelta(minutes=i) for i in range(5)]

    opening = minutes.between_time("09:30", "09:35", inclusive="left")
    if (
        len(opening) != 5
        or opening.index.has_duplicates
        or list(opening.index) != or_times
        or not (opening["volume"] > 0).all()
    ):
        return "invalid_or", None, math.nan, math.nan, Decimal("0")

    hi = float(opening["high"].max())
    lo = float(opening["low"].min())
    if hi <= lo:
        return "flat_or", None, hi, lo, Decimal("0")

    r_dec = Decimal("0.15") * _dec(atr)
    if r_dec <= 0:
        return "no_bars_or_atr", None, hi, lo, Decimal("0")

    bar_map: dict[dt.datetime, Any] = {}
    for row in minutes.itertuples():
        # Duplicate post-OR timestamps would make bar lookup ambiguous.
        if row.Index in bar_map:
            return "duplicate_timestamps", None, hi, lo, r_dec
        bar_map[row.Index] = row

    return "ok", bar_map, hi, lo, r_dec


def extract_causal_features(
    bars_through_m: dict[dt.datetime, Any],
    day: dt.date,
    tz: Any,
    m_ts: dt.datetime,
    decision_ts: dt.datetime,
    direction: int,
    entry_px: float,
    hi: float,
    lo: float,
    atr: float,
) -> dict[str, Any]:
    """Compute causal features using ONLY bars with start timestamp <= m_ts."""
    r_float = 0.15 * float(atr)
    seconds_left = float((dt.datetime.combine(day, dt.time(10, 30), tzinfo=tz) - decision_ts).total_seconds())
    or_atr = (hi - lo) / float(atr)

    # Strict check: all RTH bars [09:30, m_ts] must be present for complete VWAP.
    rth_start = dt.datetime.combine(day, dt.time(9, 30), tzinfo=tz)
    n_rth_expected = int((m_ts - rth_start).total_seconds() // 60) + 1
    rth_keys = [rth_start + dt.timedelta(minutes=i) for i in range(n_rth_expected)]

    vwap_complete = all(k in bars_through_m for k in rth_keys)
    vwap_distance = math.nan
    if vwap_complete and n_rth_expected >= 1:
        tp_vol = 0.0
        vol_sum = 0.0
        for k in rth_keys:
            b = bars_through_m[k]
            if b.volume < 0 or not (math.isfinite(b.high) and math.isfinite(b.low) and math.isfinite(b.close) and math.isfinite(b.volume)):
                vwap_complete = False
                break
            tp = (float(b.high) + float(b.low) + float(b.close)) / 3.0
            tp_vol += tp * float(b.volume)
            vol_sum += float(b.volume)
        if vwap_complete and vol_sum > 0:
            w = tp_vol / vol_sum
            vwap_distance = float(direction) * (float(entry_px) - w) / float(atr)
        else:
            vwap_complete = False

    # Trailing 3-bar price features (m-2, m-1, m) and 4-bar volume proxy (m-3..m).
    keys_3 = [m_ts - dt.timedelta(minutes=2), m_ts - dt.timedelta(minutes=1), m_ts]
    keys_4 = [m_ts - dt.timedelta(minutes=3)] + keys_3

    trail_price_ok = all(k in bars_through_m for k in keys_3)
    range3_r = math.nan
    move3_r = math.nan
    if trail_price_ok:
        bars3 = [bars_through_m[k] for k in keys_3]
        max_h = max(float(b.high) for b in bars3)
        min_l = min(float(b.low) for b in bars3)
        range3_r = (max_h - min_l) / r_float
        move3_r = float(direction) * (float(bars3[-1].close) - float(bars3[0].open)) / r_float

    vol_ok = all(k in bars_through_m and bars_through_m[k].volume >= 0 for k in keys_4)
    vol_proxy = math.nan
    if vol_ok:
        vols = [float(bars_through_m[k].volume) for k in keys_4]
        prev_mean = (math.log1p(vols[0]) + math.log1p(vols[1]) + math.log1p(vols[2])) / 3.0
        vol_proxy = math.log1p(vols[3]) - prev_mean

    feats = {
        "seconds_left": seconds_left,
        "side": float(direction),
        "or_atr": or_atr,
        "vwap_distance": vwap_distance,
        "range3_r": range3_r,
        "move3_r": move3_r,
        "vol_proxy": vol_proxy,
    }
    complete = all(math.isfinite(feats[c]) for c in FEATURE_COLS_FULL)
    feats["complete_features"] = complete
    feats["vwap_complete"] = vwap_complete
    feats["trail_price_complete"] = trail_price_ok
    feats["vol_complete"] = vol_ok
    return feats


def _check_bar_resolution(
    b: Any,
    direction: int,
    target: Decimal,
    stop: Decimal,
    dual_policy: str,
) -> int | None:
    """Resolve one complete post-entry bar, honoring open gaps before extremes."""
    op, hi, lo = _dec(b.open), _dec(b.high), _dec(b.low)
    if direction == 1:
        if op <= stop:
            return STOP_CLASS
        if op >= target:
            return TARGET_CLASS
        hit_stop = lo <= stop
        hit_target = hi >= target
    else:
        if op >= stop:
            return STOP_CLASS
        if op <= target:
            return TARGET_CLASS
        hit_stop = hi >= stop
        hit_target = lo <= target

    if hit_stop and hit_target:
        return STOP_CLASS if dual_policy == "stop_first" else TARGET_CLASS
    if hit_stop:
        return STOP_CLASS
    if hit_target:
        return TARGET_CLASS
    return None


def resolve_forward_bars(
    bar_map: dict[dt.datetime, Any],
    start_ts: dt.datetime,
    cutoff_ts: dt.datetime,
    direction: int,
    target: Decimal,
    stop: Decimal,
    dual_policy: str,
) -> tuple[int | None, str]:
    """Scan [start_ts, cutoff_ts) minute-by-minute; return (class_id or None, status)."""
    u = start_ts
    while u < cutoff_ts:
        b = bar_map.get(u)
        if b is None:
            return None, "missing_before_resolution"
        res = _check_bar_resolution(b, direction, target, stop, dual_policy)
        if res is not None:
            return res, "resolved"
        u += dt.timedelta(minutes=1)
    return UNRESOLVED_CLASS, "unresolved"


def resolve_first_touch_bars(
    bar_map: dict[dt.datetime, Any],
    trigger_ts: dt.datetime,
    cutoff_ts: dt.datetime,
    direction: int,
    hi_dec: Decimal,
    lo_dec: Decimal,
    target: Decimal,
    stop: Decimal,
    adverse_policy: str,
    dual_policy: str,
) -> tuple[int | None, str]:
    """Resolve legacy first-touch path starting inside trigger bar trigger_ts."""
    b = bar_map.get(trigger_ts)
    if b is None:
        return None, "missing_before_resolution"

    op, hi, lo = _dec(b.open), _dec(b.high), _dec(b.low)
    if direction == 1:
        entry_at_open = op >= hi_dec
        hit_stop = lo <= stop
        hit_target = hi >= target
    else:
        entry_at_open = op <= lo_dec
        hit_stop = hi >= stop
        hit_target = lo <= target

    if entry_at_open:
        if hit_stop and hit_target:
            return (STOP_CLASS if dual_policy == "stop_first" else TARGET_CLASS), "resolved_trigger_open_dual"
        if hit_stop:
            return STOP_CLASS, "resolved_trigger_open_forced"
        if hit_target:
            return TARGET_CLASS, "resolved_trigger_open_forced"
    else:
        if adverse_policy == "adverse_before":
            # Stop inside trigger bar occurs before entry; target can only happen after entry.
            if hit_target:
                return TARGET_CLASS, "resolved_trigger_adverse_before"
        elif adverse_policy == "adverse_after":
            if hit_stop and hit_target:
                return (STOP_CLASS if dual_policy == "stop_first" else TARGET_CLASS), "resolved_trigger_adverse_after_dual"
            if hit_stop:
                return STOP_CLASS, "resolved_trigger_adverse_after"
            if hit_target:
                return TARGET_CLASS, "resolved_trigger_forced_target"
        else:
            raise ValueError(f"Unknown adverse_policy: {adverse_policy}")

    return resolve_forward_bars(
        bar_map,
        trigger_ts + dt.timedelta(minutes=1),
        cutoff_ts,
        direction,
        target,
        stop,
        dual_policy,
    )


def build_datasets(
    boards: list[tuple[dt.date, str, pd.DataFrame, dict[str, pd.DataFrame]]],
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Build primary close-entry rows and legacy first-touch rows with full attrition counts."""
    close_rows: list[dict[str, Any]] = []
    touch_rows: list[dict[str, Any]] = []
    attrition: dict[str, int] = {
        "boards": len(boards),
        "candidates": 0,
        "no_bars_or_atr": 0,
        "invalid_or": 0,
        "flat_or": 0,
        "duplicate_timestamps": 0,
        "valid_or": 0,
        # Close-entry attrition
        "close_no_breakout": 0,
        "close_missing_before_decision": 0,
        "close_at_or_after_cutoff": 0,
        "close_candidates_with_t_lt_1030": 0,
        "close_incomplete_features": 0,
        "close_missing_before_resolution": 0,
        "close_evaluable_rows": 0,
        "close_evaluable_excl_0935": 0,
        "close_prior_touch_and_reverse": 0,
        "close_prior_touch_same_edge": 0,
        "close_prior_touch_opp_edge": 0,
        "close_dual_hit_differ": 0,
        # Legacy first-touch attrition (reconciling audit_timing.py)
        "touch_no_observed_touch": 0,
        "touch_missing_before_trigger": 0,
        "touch_observed_first_touch": 0,
        "touch_both_edges_excluded": 0,
        "touch_incomplete_features": 0,
        "touch_evaluable_adverse_before_stop": 0,
        "touch_evaluable_adverse_after_stop": 0,
    }

    for session_idx, (day, hhmm, board, bars_by_sym) in enumerate(boards):
        for r in board.itertuples():
            attrition["candidates"] += 1
            g = bars_by_sym.get(r.symbol)
            status, bar_map, hi, lo, r_dec = validate_or_and_prepare(day, g, r.atr)
            if status != "ok" or bar_map is None:
                attrition[status] += 1
                continue

            attrition["valid_or"] += 1
            tz = next(iter(bar_map)).tzinfo
            post_start = dt.datetime.combine(day, dt.time(9, 35), tzinfo=tz)
            cutoff = dt.datetime.combine(day, dt.time(10, 30), tzinfo=tz)
            hi_dec, lo_dec = _dec(hi), _dec(lo)

            # --- 1. Primary close-entry proxy ---
            prior_touch_same = False
            prior_touch_opp = False
            prior_touch_any = False
            close_bar = None
            close_status = "close_no_breakout"
            u = post_start
            while u < cutoff:
                b = bar_map.get(u)
                if b is None:
                    close_status = "close_missing_before_decision"
                    break
                if b.close >= hi or b.close <= lo:
                    if u + dt.timedelta(minutes=1) >= cutoff:
                        close_status = "close_at_or_after_cutoff"
                    else:
                        close_bar = b
                        close_status = "ok"
                    break
                # Bar u closed strictly inside (lo, hi); track if it touched an edge.
                touched_hi = b.high >= hi
                touched_lo = b.low <= lo
                if touched_hi or touched_lo:
                    prior_touch_any = True
                u += dt.timedelta(minutes=1)

            if close_bar is None:
                attrition[close_status] += 1
            else:
                attrition["close_candidates_with_t_lt_1030"] += 1
                s_ts = close_bar.Index
                t_ts = s_ts + dt.timedelta(minutes=1)
                d = 1 if close_bar.close >= hi else -1
                e_dec = _dec(close_bar.close)
                target = e_dec + d * Decimal("1.5") * r_dec
                stop = e_dec - d * r_dec

                # Check directional prior touch-and-reverse strictly before s_ts.
                check_u = post_start
                while check_u < s_ts:
                    pb = bar_map[check_u]
                    if d == 1:
                        if pb.high >= hi:
                            prior_touch_same = True
                        if pb.low <= lo:
                            prior_touch_opp = True
                    else:
                        if pb.low <= lo:
                            prior_touch_same = True
                        if pb.high >= hi:
                            prior_touch_opp = True
                    check_u += dt.timedelta(minutes=1)

                if prior_touch_any:
                    attrition["close_prior_touch_and_reverse"] += 1
                if prior_touch_same:
                    attrition["close_prior_touch_same_edge"] += 1
                if prior_touch_opp:
                    attrition["close_prior_touch_opp_edge"] += 1

                # Causal features strictly using bars with timestamp <= s_ts.
                causal_bars = {k: v for k, v in bar_map.items() if k <= s_ts}
                feats = extract_causal_features(
                    causal_bars,
                    day,
                    tz,
                    s_ts,
                    t_ts,
                    d,
                    float(close_bar.close),
                    hi,
                    lo,
                    float(r.atr),
                )
                y_stop, st_stop = resolve_forward_bars(bar_map, t_ts, cutoff, d, target, stop, "stop_first")
                y_tgt, st_tgt = resolve_forward_bars(bar_map, t_ts, cutoff, d, target, stop, "target_first")

                if not feats["complete_features"]:
                    attrition["close_incomplete_features"] += 1
                if y_stop is None:
                    attrition["close_missing_before_resolution"] += 1
                if feats["complete_features"] and y_stop is not None:
                    attrition["close_evaluable_rows"] += 1
                    if s_ts.time() >= dt.time(9, 36):
                        attrition["close_evaluable_excl_0935"] += 1
                    if y_stop != y_tgt:
                        attrition["close_dual_hit_differ"] += 1

                close_rows.append(
                    {
                        "session_idx": session_idx,
                        "date": day.isoformat(),
                        "hhmm": hhmm,
                        "symbol": r.symbol,
                        "atr": float(r.atr),
                        "R": float(r_dec),
                        "hi": hi,
                        "lo": lo,
                        "bar_start": s_ts.isoformat(),
                        "decision_ts": t_ts.isoformat(),
                        "decision_bucket": _elapsed_bucket(t_ts.time()),
                        "is_0935_bar": s_ts.time() == dt.time(9, 35),
                        "direction": d,
                        "entry_px": float(close_bar.close),
                        "prior_touch_any": prior_touch_any,
                        "prior_touch_same": prior_touch_same,
                        "prior_touch_opp": prior_touch_opp,
                        "y_both_stop": y_stop,
                        "y_both_target": y_tgt,
                        "label_status": st_stop,
                        **feats,
                    }
                )

            # --- 2. Legacy first-touch diagnostic ---
            touch_bar = None
            touch_status = "touch_no_observed_touch"
            u = post_start
            while u < cutoff:
                b = bar_map.get(u)
                if b is None:
                    touch_status = "touch_missing_before_trigger"
                    break
                if b.high >= hi or b.low <= lo:
                    touch_bar = b
                    touch_status = "ok"
                    break
                u += dt.timedelta(minutes=1)

            if touch_bar is None:
                attrition[touch_status] += 1
                continue

            attrition["touch_observed_first_touch"] += 1
            if touch_bar.high >= hi and touch_bar.low <= lo:
                attrition["touch_both_edges_excluded"] += 1
                continue

            s_touch = touch_bar.Index
            d_t = 1 if touch_bar.high >= hi else -1
            e_t_dec = max(hi_dec, _dec(touch_bar.open)) if d_t == 1 else min(lo_dec, _dec(touch_bar.open))
            e_t_flt = float(e_t_dec)
            tgt_t = e_t_dec + d_t * Decimal("1.5") * r_dec
            stp_t = e_t_dec - d_t * r_dec

            m_feat = s_touch - dt.timedelta(minutes=1)
            causal_bars_t = {k: v for k, v in bar_map.items() if k < s_touch}
            feats_t = extract_causal_features(
                causal_bars_t,
                day,
                tz,
                m_feat,
                s_touch,
                d_t,
                e_t_flt,
                hi,
                lo,
                float(r.atr),
            )
            if not feats_t["complete_features"]:
                attrition["touch_incomplete_features"] += 1

            y_ab_sf, st_ab_sf = resolve_first_touch_bars(
                bar_map, s_touch, cutoff, d_t, hi_dec, lo_dec, tgt_t, stp_t, "adverse_before", "stop_first"
            )
            y_ab_tf, st_ab_tf = resolve_first_touch_bars(
                bar_map, s_touch, cutoff, d_t, hi_dec, lo_dec, tgt_t, stp_t, "adverse_before", "target_first"
            )
            y_aa_sf, st_aa_sf = resolve_first_touch_bars(
                bar_map, s_touch, cutoff, d_t, hi_dec, lo_dec, tgt_t, stp_t, "adverse_after", "stop_first"
            )
            y_aa_tf, st_aa_tf = resolve_first_touch_bars(
                bar_map, s_touch, cutoff, d_t, hi_dec, lo_dec, tgt_t, stp_t, "adverse_after", "target_first"
            )
            if feats_t["complete_features"] and y_ab_sf is not None:
                attrition["touch_evaluable_adverse_before_stop"] += 1
            if feats_t["complete_features"] and y_aa_sf is not None:
                attrition["touch_evaluable_adverse_after_stop"] += 1

            touch_rows.append(
                {
                    "session_idx": session_idx,
                    "date": day.isoformat(),
                    "hhmm": hhmm,
                    "symbol": r.symbol,
                    "atr": float(r.atr),
                    "R": float(r_dec),
                    "hi": hi,
                    "lo": lo,
                    "trigger_ts": s_touch.isoformat(),
                    "decision_bucket": _elapsed_bucket(s_touch.time()),
                    "is_0935_bar": s_touch.time() == dt.time(9, 35),
                    "entry_at_open": bool(
                        (_dec(touch_bar.open) >= hi_dec) if d_t == 1 else (_dec(touch_bar.open) <= lo_dec)
                    ),
                    "direction": d_t,
                    "entry_px": e_t_flt,
                    "y_adv_before_both_stop": y_ab_sf,
                    "y_adv_before_both_target": y_ab_tf,
                    "y_adv_after_both_stop": y_aa_sf,
                    "y_adv_after_both_target": y_aa_tf,
                    "status_ab_sf": st_ab_sf,
                    "status_ab_tf": st_ab_tf,
                    "status_aa_sf": st_aa_sf,
                    "status_aa_tf": st_aa_tf,
                    **feats_t,
                }
            )

    return pd.DataFrame(close_rows), pd.DataFrame(touch_rows), attrition
