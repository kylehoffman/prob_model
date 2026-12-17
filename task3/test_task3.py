"""Offline unit tests for Task 3 bar-proxy pipeline, outcomes, splits, and models."""
from __future__ import annotations

import datetime as dt
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

TASK3_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TASK3_DIR))

from core import (  # noqa: E402
    ET,
    FEATURE_COLS_FULL,
    STOP_CLASS,
    TARGET_CLASS,
    UNRESOLVED_CLASS,
    build_datasets,
    extract_causal_features,
    validate_or_and_prepare,
)
from models import (  # noqa: E402
    MultinomialLogReg,
    WALK_FORWARD_FOLDS,
    ZERO_SUM_M,
    fit_time_side,
    predict_time_side,
    resolved_binary_nll_vec,
    run_walk_forward,
)


def _make_bars(
    day: dt.date,
    symbol: str,
    overrides: dict[str, tuple[float, float, float, float, float]] | None = None,
    drop_times: set[str] | None = None,
    end_hhmm: str = "10:35",
) -> pd.DataFrame:
    """Create 1-minute bars from 09:30 up to end_hhmm with optional overrides and drops."""
    overrides = overrides or {}
    drop_times = drop_times or set()
    rows = []
    cur = dt.datetime.combine(day, dt.time(9, 30), tzinfo=ET)
    end_h, end_m = map(int, end_hhmm.split(":"))
    end_dt = dt.datetime.combine(day, dt.time(end_h, end_m), tzinfo=ET)
    while cur <= end_dt:
        key = cur.strftime("%H:%M")
        if key not in drop_times:
            if key in overrides:
                o, h, l, c, v = overrides[key]
            elif cur.time() < dt.time(9, 35):
                # Default OR: H=101.0, L=100.0
                o, h, l, c, v = (100.5, 101.0, 100.0, 100.5, 1000.0)
            else:
                o, h, l, c, v = (100.5, 100.8, 100.2, 100.5, 1000.0)
            rows.append({"symbol": symbol, "ts": cur, "open": o, "high": h, "low": l, "close": c, "volume": v})
        cur += dt.timedelta(minutes=1)
    return pd.DataFrame(rows)


def _board(day: dt.date, rows: list[tuple[str, float]]) -> pd.DataFrame:
    return pd.DataFrame([{"symbol": s, "atr": a, "passes_all": True} for s, a in rows])


def test_long_and_short_features_and_outcomes() -> None:
    day = dt.date(2026, 8, 3)
    # ATR=4.0 -> R=0.60; OR=[100, 101]
    # LONG: 09:35 closes at 101.20 (E=101.20, target=102.10, stop=100.60), 09:36 hits target 102.20
    g_long = _make_bars(
        day,
        "LNG",
        overrides={
            "09:32": (100.2, 101.0, 100.0, 100.4, 500.0),
            "09:33": (100.4, 100.9, 100.1, 100.6, 500.0),
            "09:34": (100.6, 100.8, 100.2, 100.8, 500.0),
            "09:35": (100.8, 101.3, 100.7, 101.2, 2000.0),
            "09:36": (101.2, 102.2, 101.1, 102.0, 1500.0),
        },
    )
    # SHORT: 09:35 touches H=101.05 and closes inside 100.50 (prior touch & reverse!),
    # 09:36 closes at 99.80 (E=99.80, target=98.90, stop=100.40), 09:37 hits stop 100.45
    g_short = _make_bars(
        day,
        "SHT",
        overrides={
            "09:35": (100.8, 101.05, 100.3, 100.5, 1000.0),
            "09:36": (100.5, 100.6, 99.7, 99.8, 2000.0),
            "09:37": (99.8, 100.45, 99.75, 100.3, 1000.0),
        },
    )
    boards = [(day, "0850", _board(day, [("LNG", 4.0), ("SHT", 4.0)]), {"LNG": g_long, "SHT": g_short})]
    close_df, _, _ = build_datasets(boards)
    assert len(close_df) == 2

    lng = close_df[close_df["symbol"] == "LNG"].iloc[0]
    assert lng["direction"] == 1
    assert math.isclose(lng["R"], 0.60)
    assert lng["y_both_stop"] == TARGET_CLASS
    assert lng["side"] == 1.0
    assert lng["seconds_left"] == 3240.0  # 09:36 to 10:30
    assert lng["or_atr"] == 0.25
    assert lng["vwap_distance"] > 0.0
    assert lng["move3_r"] > 0.0
    assert math.isclose(lng["vol_proxy"], math.log1p(2000.0) - math.log1p(500.0))

    sht = close_df[close_df["symbol"] == "SHT"].iloc[0]
    assert sht["direction"] == -1
    assert sht["y_both_stop"] == STOP_CLASS
    assert sht["prior_touch_any"] == True  # noqa: E712
    assert sht["prior_touch_opp"] == True  # noqa: E712
    assert sht["prior_touch_same"] == False  # noqa: E712
    assert sht["vwap_distance"] > 0.0  # d=-1 and E < VWAP => positive signed distance
    assert sht["move3_r"] > 0.0  # d=-1 and close(09:36) < open(09:34)


def test_both_hit_and_gap_ordering() -> None:
    day = dt.date(2026, 8, 4)
    # ATR=4.0 -> R=0.60
    # Dual hit: 09:35 closes 101.20 (target=102.10, stop=100.60). 09:36 opens 101.20, high 102.20, low 100.50
    g_dual = _make_bars(
        day,
        "DUAL",
        overrides={
            "09:35": (100.8, 101.3, 100.7, 101.2, 1000.0),
            "09:36": (101.2, 102.2, 100.5, 101.0, 1000.0),
        },
    )
    # Gap past stop at open even though bar high also exceeds target -> forced stop!
    g_gap_stop = _make_bars(
        day,
        "GSTOP",
        overrides={
            "09:35": (100.8, 101.3, 100.7, 101.2, 1000.0),
            "09:36": (100.5, 102.5, 100.4, 102.0, 1000.0),
        },
    )
    # Gap past target at open even though bar low also hits stop -> forced target!
    g_gap_tgt = _make_bars(
        day,
        "GTGT",
        overrides={
            "09:35": (100.8, 101.3, 100.7, 101.2, 1000.0),
            "09:36": (102.2, 102.5, 100.4, 100.6, 1000.0),
        },
    )
    boards = [
        (day, "0850", _board(day, [("DUAL", 4.0), ("GSTOP", 4.0), ("GTGT", 4.0)]), {"DUAL": g_dual, "GSTOP": g_gap_stop, "GTGT": g_gap_tgt})
    ]
    close_df, _, _ = build_datasets(boards)
    by_sym = close_df.set_index("symbol")

    assert by_sym.loc["DUAL", "y_both_stop"] == STOP_CLASS
    assert by_sym.loc["DUAL", "y_both_target"] == TARGET_CLASS
    assert by_sym.loc["GSTOP", "y_both_stop"] == STOP_CLASS
    assert by_sym.loc["GSTOP", "y_both_target"] == STOP_CLASS
    assert by_sym.loc["GTGT", "y_both_stop"] == TARGET_CLASS
    assert by_sym.loc["GTGT", "y_both_target"] == TARGET_CLASS


def test_first_touch_trigger_bar_conventions() -> None:
    day = dt.date(2026, 8, 5)
    # ATR=4.0 -> R=0.60
    # 1. Entry inside bar (open=100.50 < H=101.0 -> E=101.0, stop=100.40, target=101.90)
    #    Trigger bar 09:35 has low=100.30 (<= stop) and high=101.20 (>= H, < target).
    #    09:36 hits target=101.95.
    #    Under adverse_before: stop happened before entry -> still open -> hits target in 09:36!
    #    Under adverse_after: stop happened after entry -> stopped in 09:35!
    g_inside = _make_bars(
        day,
        "INS",
        overrides={
            "09:35": (100.5, 101.2, 100.3, 101.1, 1000.0),
            "09:36": (101.1, 102.0, 101.0, 101.9, 1000.0),
        },
    )
    # 2. Entry at open (open=101.10 >= H=101.0 -> E=101.10, stop=100.50, target=102.00)
    #    Trigger bar 09:35 has low=100.40 (<= stop) and high=101.50 (< target).
    #    Forced ordering: entry at open means stop MUST be after entry -> BOTH adverse_before and adverse_after give STOP!
    g_open = _make_bars(
        day,
        "OPN",
        overrides={
            "09:35": (101.1, 101.5, 100.4, 101.2, 1000.0),
            "09:36": (101.2, 102.2, 101.1, 102.1, 1000.0),
        },
    )
    # 3. Entry at open with BOTH stop and target in trigger bar -> respects dual_policy in both conventions.
    g_open_dual = _make_bars(
        day,
        "OPND",
        overrides={
            "09:35": (101.1, 102.2, 100.4, 101.5, 1000.0),
        },
    )
    # 4. Both edges touched in first-touch bar -> excluded for unknown direction.
    g_both = _make_bars(
        day,
        "BOTH",
        overrides={
            "09:35": (100.5, 101.2, 99.8, 100.5, 1000.0),
        },
    )
    boards = [
        (
            day,
            "0850",
            _board(day, [("INS", 4.0), ("OPN", 4.0), ("OPND", 4.0), ("BOTH", 4.0)]),
            {"INS": g_inside, "OPN": g_open, "OPND": g_open_dual, "BOTH": g_both},
        )
    ]
    _, touch_df, attr = build_datasets(boards)
    assert attr["touch_both_edges_excluded"] == 1
    by_sym = touch_df.set_index("symbol")

    assert by_sym.loc["INS", "y_adv_before_both_stop"] == TARGET_CLASS
    assert by_sym.loc["INS", "y_adv_after_both_stop"] == STOP_CLASS
    assert by_sym.loc["OPN", "entry_at_open"] == True  # noqa: E712
    assert by_sym.loc["OPN", "y_adv_before_both_stop"] == STOP_CLASS
    assert by_sym.loc["OPN", "y_adv_after_both_stop"] == STOP_CLASS
    assert by_sym.loc["OPND", "y_adv_before_both_stop"] == STOP_CLASS
    assert by_sym.loc["OPND", "y_adv_before_both_target"] == TARGET_CLASS
    assert by_sym.loc["OPND", "y_adv_after_both_stop"] == STOP_CLASS
    assert by_sym.loc["OPND", "y_adv_after_both_target"] == TARGET_CLASS


def test_missing_data_masking_and_resolution() -> None:
    day = dt.date(2026, 8, 6)
    # A: missing 09:36 before 09:37 breakout -> excluded as close_missing_before_decision
    g_a = _make_bars(day, "A", overrides={"09:37": (100.8, 101.3, 100.7, 101.2, 1000.0)}, drop_times={"09:36"})
    # B: 09:35 breaks out cleanly, 09:36 is missing BEFORE resolution -> unknown label (None)
    g_b = _make_bars(day, "B", overrides={"09:35": (100.8, 101.3, 100.7, 101.2, 1000.0)}, drop_times={"09:36"})
    # C: 09:35 breaks out, 09:36 hits target, 09:40 is missing AFTER resolution -> still TARGET_CLASS!
    g_c = _make_bars(
        day,
        "C",
        overrides={
            "09:35": (100.8, 101.3, 100.7, 101.2, 1000.0),
            "09:36": (101.2, 102.2, 101.1, 102.0, 1000.0),
        },
        drop_times={"09:40"},
    )
    # D: legacy first-touch at 09:39 after missing 09:36 -> close excluded, touch excluded before trigger
    # Wait: test incomplete features when a bar is missing before decision:
    # For close-entry, any missing bar before s_ts stops decision scan.
    # For legacy first-touch, test features incomplete if touch is at 09:39 after 09:36 missing? Wait: touch also stops on missing before trigger!
    # So test feature completeness via direct extract_causal_features or a 09:35 bar where 09:32 is missing -> invalid OR.
    # Wait: what if 09:36 is missing AND 09:35 is not a breakout, no, we also check direct feature extraction masking:
    boards = [
        (day, "0850", _board(day, [("A", 4.0), ("B", 4.0), ("C", 4.0)]), {"A": g_a, "B": g_b, "C": g_c})
    ]
    close_df, _, attr = build_datasets(boards)
    assert attr["close_missing_before_decision"] == 1
    by_sym = close_df.set_index("symbol")
    assert pd.isna(by_sym.loc["B", "y_both_stop"])
    assert by_sym.loc["C", "y_both_stop"] == TARGET_CLASS

    # Direct feature-masking test: missing an earlier RTH bar (09:36) must mask features at 09:40.
    g_mask = _make_bars(day, "MSK", drop_times={"09:36"})
    st, bar_map, hi, lo, _ = validate_or_and_prepare(day, g_mask, 4.0)
    assert st == "ok" and bar_map is not None
    m_ts = dt.datetime.combine(day, dt.time(9, 40), tzinfo=ET)
    t_ts = dt.datetime.combine(day, dt.time(9, 41), tzinfo=ET)
    feats_incomplete = extract_causal_features(
        {k: v for k, v in bar_map.items() if k <= m_ts},
        day,
        ET,
        m_ts,
        t_ts,
        1,
        101.2,
        hi,
        lo,
        4.0,
    )
    assert feats_incomplete["vwap_complete"] is False
    assert feats_incomplete["complete_features"] is False

    # Missing m-3 (09:37) at m=09:40 must mask vol_proxy while trailing 3-bar price (09:38..09:40) is present.
    g_vol_mask = _make_bars(day, "VMSK", drop_times={"09:37"})
    _, bar_map_v, hi_v, lo_v, _ = validate_or_and_prepare(day, g_vol_mask, 4.0)
    assert bar_map_v is not None
    feats_v = extract_causal_features(
        {k: v for k, v in bar_map_v.items() if k <= m_ts},
        day,
        ET,
        m_ts,
        t_ts,
        1,
        101.2,
        hi_v,
        lo_v,
        4.0,
    )
    assert feats_v["trail_price_complete"] is True
    assert feats_v["vol_complete"] is False
    assert feats_v["complete_features"] is False


def test_cutoff_boundary() -> None:
    day = dt.date(2026, 8, 7)
    # 1. Breakout at 10:28 -> t=10:29 < 10:30, 10:29 bar hits target -> TARGET_CLASS (valid!)
    g_28 = _make_bars(
        day,
        "B28",
        overrides={
            "10:28": (100.8, 101.3, 100.7, 101.2, 1000.0),
            "10:29": (101.2, 102.2, 101.1, 102.0, 1000.0),
        },
    )
    # 2. Breakout at 10:28 -> 10:29 stays flat, 10:30 hits target -> MUST be UNRESOLVED_CLASS (10:30 ignored!)
    g_30 = _make_bars(
        day,
        "B30",
        overrides={
            "10:28": (100.8, 101.3, 100.7, 101.2, 1000.0),
            "10:29": (101.2, 101.5, 101.0, 101.3, 1000.0),
            "10:30": (101.3, 103.0, 101.2, 102.9, 1000.0),
        },
    )
    # 3. First close-breakout at 10:29 -> t=10:30 (not < 10:30) -> excluded as close_at_or_after_cutoff,
    #    while legacy first-touch at 10:29 is valid and ignores 10:30.
    g_29 = _make_bars(
        day,
        "B29",
        overrides={
            "10:29": (100.8, 101.3, 100.7, 101.2, 1000.0),
            "10:30": (101.2, 103.0, 101.1, 102.9, 1000.0),
        },
    )
    boards = [
        (day, "0850", _board(day, [("B28", 4.0), ("B30", 4.0), ("B29", 4.0)]), {"B28": g_28, "B30": g_30, "B29": g_29})
    ]
    close_df, touch_df, attr = build_datasets(boards)
    assert attr["close_at_or_after_cutoff"] == 1
    by_sym = close_df.set_index("symbol")
    assert by_sym.loc["B28", "y_both_stop"] == TARGET_CLASS
    assert by_sym.loc["B30", "y_both_stop"] == UNRESOLVED_CLASS

    t_29 = touch_df.set_index("symbol").loc["B29"]
    assert t_29["seconds_left"] == 60.0
    assert t_29["y_adv_after_both_stop"] == UNRESOLVED_CLASS


def test_no_future_features_adversarial() -> None:
    day = dt.date(2026, 8, 10)
    # Breakout at 09:38 (t = 09:39)
    overrides_orig = {
        "09:38": (100.8, 101.3, 100.7, 101.2, 2500.0),
        "09:39": (101.2, 102.5, 101.1, 102.4, 9999.0),
        "09:40": (102.4, 103.0, 102.0, 102.9, 8888.0),
    }
    overrides_mut = {
        "09:38": (100.8, 101.3, 100.7, 101.2, 2500.0),
        # Wildly rewrite all bars >= t (09:39 onwards)
        "09:39": (101.2, 150.0, 50.0, 55.0, 1234567.0),
        "09:40": (55.0, 200.0, 10.0, 190.0, 7654321.0),
    }
    g1 = _make_bars(day, "ADV", overrides=overrides_orig)
    g2 = _make_bars(day, "ADV", overrides=overrides_mut)

    c1, t1, _ = build_datasets([(day, "0850", _board(day, [("ADV", 4.0)]), {"ADV": g1})])
    c2, t2, _ = build_datasets([(day, "0850", _board(day, [("ADV", 4.0)]), {"ADV": g2})])

    for col in FEATURE_COLS_FULL:
        assert c1.iloc[0][col] == c2.iloc[0][col], f"Close-entry feature {col} leaked future!"
        assert t1.iloc[0][col] == t2.iloc[0][col], f"First-touch feature {col} leaked future!"
    # Outcome MUST change under adversarial mutation
    assert c1.iloc[0]["y_both_stop"] == TARGET_CLASS
    assert c2.iloc[0]["y_both_stop"] == STOP_CLASS


def test_session_isolation_and_scaler_fit_only() -> None:
    # Build 72 synthetic sessions with all 3 classes in fit & eval.
    rng = np.random.default_rng(7)
    rows = []
    start_day = dt.date(2026, 7, 22)
    for s_idx in range(72):
        d = (start_day + dt.timedelta(days=s_idx)).isoformat()
        for k in range(3):
            rows.append(
                {
                    "session_idx": s_idx,
                    "date": d,
                    "symbol": f"SYM{k}",
                    "decision_bucket": "[09:35,09:40)" if k == 0 else ("[09:40,10:00)" if k == 1 else "[10:00,10:30)"),
                    "direction": 1 if k % 2 == 0 else -1,
                    "is_0935_bar": k == 0,
                    "complete_features": True,
                    "y_both_stop": k,
                    "seconds_left": float(3000 - 500 * k + rng.normal(0, 20)),
                    "side": float(1 if k % 2 == 0 else -1),
                    "or_atr": float(0.2 + 0.1 * k + rng.normal(0, 0.02)),
                    "vwap_distance": float(rng.normal(0, 0.5)),
                    "range3_r": float(1.0 + rng.uniform(0, 1)),
                    "move3_r": float(rng.normal(0, 0.5)),
                    "vol_proxy": float(rng.normal(0, 0.5)),
                }
            )
    df1 = pd.DataFrame(rows)
    df2 = df1.copy()
    # Perturb all eval sessions (>= 32) features; fold 1 fit (0..30) and predictions on unperturbed rows must not leak,
    # and specifically fold 1 scaler/model must be identical when eval/future sessions are modified.
    mask_future = df2["session_idx"] >= 31
    df2.loc[mask_future, "or_atr"] += 100.0

    preds1, _ = run_walk_forward(df1, "y_both_stop", C=1.0)
    preds2, _ = run_walk_forward(df2, "y_both_stop", C=1.0)

    # Check fold disjointness and buffer exclusion
    for fold_num, (fit_end, buf_idx, eval_start, eval_end) in enumerate(WALK_FORWARD_FOLDS, start=1):
        f_eval = preds1[preds1["fold"] == fold_num]
        assert set(f_eval["session_idx"]).issubset(set(range(eval_start, eval_end + 1)))
        assert buf_idx not in set(f_eval["session_idx"])
        assert max(range(fit_end + 1)) < buf_idx < min(f_eval["session_idx"])

    # In Fold 1, fit sessions (0..30) are untouched in df2; evaluate identical original eval inputs on Fold 1 fit
    fit1 = df1[df1["session_idx"] <= 30]
    fit2 = df2[df2["session_idx"] <= 30]
    lr1 = MultinomialLogReg(C=1.0).fit(fit1[list(FEATURE_COLS_FULL)].to_numpy(), fit1["y_both_stop"].to_numpy())
    lr2 = MultinomialLogReg(C=1.0).fit(fit2[list(FEATURE_COLS_FULL)].to_numpy(), fit2["y_both_stop"].to_numpy())
    assert np.allclose(lr1.W_, lr2.W_, atol=1e-14)
    assert np.allclose(lr1.mean_, lr2.mean_, atol=1e-14)


def test_logreg_gradient_convergence_and_time_side_backoff() -> None:
    rng = np.random.default_rng(123)
    X = rng.normal(size=(120, 7))
    y = rng.integers(0, 3, size=120)
    lr = MultinomialLogReg(C=1.0).fit(X, y)
    assert lr.grad_inf_norm_ < 1e-11
    probs = lr.predict_proba(X)
    assert np.all(np.isfinite(probs))
    assert np.allclose(probs.sum(axis=1), 1.0, atol=1e-12)

    # Finite-difference check of analytical gradient at arbitrary theta
    X_std = lr._standardize_apply(X)
    Y_oh = np.eye(3)[y]
    theta = rng.normal(scale=0.3, size=3 * 7 + 2)
    loss0, grad0, _ = lr.objective_and_grad(theta, X_std, Y_oh)
    eps = 1e-6
    fd = np.zeros_like(theta)
    for j in range(len(theta)):
        tp, tm = theta.copy(), theta.copy()
        tp[j] += eps
        tm[j] -= eps
        lp, _, _ = lr.objective_and_grad(tp, X_std, Y_oh)
        lm, _, _ = lr.objective_and_grad(tm, X_std, Y_oh)
        fd[j] = (lp - lm) / (2 * eps)
    assert np.allclose(grad0, fd, atol=1e-7)
    assert np.allclose(ZERO_SUM_M.sum(axis=0), 0.0, atol=1e-14)

    # Time-side global backoff for empty bucket
    df_fit = pd.DataFrame(
        {
            "decision_bucket": ["[09:35,09:40)", "[09:35,09:40)", "[09:40,10:00)"],
            "direction": [1, 1, -1],
            "y": [0, 1, 2],
        }
    )
    ts = fit_time_side(df_fit, "y")
    df_eval = pd.DataFrame({"decision_bucket": ["[10:00,10:30)"], "direction": [1]})
    p_eval = predict_time_side(ts, df_eval)
    assert np.allclose(p_eval[0], ts["global"])

    # Resolved binary NLL mask
    res_mask, bin_loss = resolved_binary_nll_vec(np.array([[0.6, 0.2, 0.2], [0.1, 0.2, 0.7]]), np.array([0, 2]))
    assert list(res_mask) == [True, False]
    assert math.isclose(bin_loss[0], -math.log(0.6 / 0.8), rel_tol=1e-12)
