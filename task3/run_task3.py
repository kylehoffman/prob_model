"""Reproducible execution script for Task 3 bar-proxy signal test."""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

TASK3_DIR = Path(__file__).resolve().parent
PROB_DIR = TASK3_DIR.parent
ROOT = PROB_DIR.parent
sys.path.insert(0, str(TASK3_DIR))
sys.path.insert(0, str(ROOT / "scripts"))

from core import FEATURE_COLS_FULL, build_datasets  # noqa: E402
from live_replay import load_boards  # noqa: E402
from models import MultinomialLogReg, WALK_FORWARD_FOLDS, run_walk_forward, summarize_predictions  # noqa: E402

DATA_DIR = TASK3_DIR / "data"


def _load_target_boards() -> list[tuple[dt.date, str, pd.DataFrame, dict[str, pd.DataFrame]]]:
    boards = load_boards(ROOT / "output", ROOT / "data/cache/bars")
    return [
        (day, hhmm, board, bars)
        for day, hhmm, board, bars in boards
        if dt.date(2026, 7, 22) <= day <= dt.date(2026, 12, 15) and hhmm < "0920"
    ]


def _fit_coef_snapshot(df: pd.DataFrame, y_col: str) -> dict[str, Any]:
    """Fit on Fold 4 training sessions (0..60) purely to inspect standardized logreg weights."""
    fit_end = WALK_FORWARD_FOLDS[-1][0]
    sub = df[df["complete_features"] & df[y_col].notna() & (df["session_idx"] <= fit_end)].copy()
    lr = MultinomialLogReg(C=1.0).fit(sub[list(FEATURE_COLS_FULL)].to_numpy(), sub[y_col].to_numpy(dtype=int))
    assert lr.W_ is not None and lr.b_ is not None
    return {
        "fit_n": int(len(sub)),
        "features": list(FEATURE_COLS_FULL),
        "W_target_stop_unres": lr.W_.tolist(),
        "b_target_stop_unres": lr.b_.tolist(),
        "grad_inf_norm": lr.grad_inf_norm_,
    }


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    boards = _load_target_boards()
    close_df, touch_df, attrition = build_datasets(boards)

    # Assert exact reconciliation against audit_timing.py.
    assert attrition["boards"] == 72, attrition
    assert attrition["candidates"] == 886, attrition
    assert attrition["no_bars_or_atr"] == 1, attrition
    assert attrition["invalid_or"] == 2, attrition
    assert attrition["flat_or"] == 0, attrition
    assert attrition["touch_no_observed_touch"] == 47, attrition
    assert attrition["touch_observed_first_touch"] == 836, attrition

    close_df.to_csv(DATA_DIR / "close_entry_rows.csv", index=False)
    touch_df.to_csv(DATA_DIR / "first_touch_rows.csv", index=False)

    scenarios: dict[str, Any] = {}

    # Primary close-entry scenarios
    for name, df_src, y_col in (
        ("close_both_stop", close_df, "y_both_stop"),
        ("close_both_target", close_df, "y_both_target"),
        ("close_excl0935_both_stop", close_df[~close_df["is_0935_bar"]].copy(), "y_both_stop"),
        ("close_excl0935_both_target", close_df[~close_df["is_0935_bar"]].copy(), "y_both_target"),
    ):
        preds, fold_stats = run_walk_forward(df_src, y_col, C=1.0)
        preds.to_csv(DATA_DIR / f"preds_{name}.csv", index=False)
        scenarios[name] = {
            "fold_stats": fold_stats,
            "summary": summarize_predictions(preds),
            "fold4_coefs": _fit_coef_snapshot(df_src, y_col),
        }

    # Legacy first-touch diagnostic scenarios (kept strictly separate)
    for name, y_col in (
        ("touch_adv_before_both_stop", "y_adv_before_both_stop"),
        ("touch_adv_before_both_target", "y_adv_before_both_target"),
        ("touch_adv_after_both_stop", "y_adv_after_both_stop"),
        ("touch_adv_after_both_target", "y_adv_after_both_target"),
    ):
        preds, fold_stats = run_walk_forward(touch_df, y_col, C=1.0)
        preds.to_csv(DATA_DIR / f"preds_{name}.csv", index=False)
        scenarios[name] = {
            "fold_stats": fold_stats,
            "summary": summarize_predictions(preds),
        }

    # Additional attrition details on close_df and touch_df
    close_eval_mask = close_df["complete_features"] & close_df["y_both_stop"].notna()
    close_eval = close_df[close_eval_mask]
    extra = {
        "session_dates": [d.isoformat() for d, _, _, _ in boards],
        "close_total_rows": int(len(close_df)),
        "close_evaluable_rows": int(len(close_eval)),
        "close_evaluable_0935": int(close_eval["is_0935_bar"].sum()),
        "close_evaluable_excl_0935": int((~close_eval["is_0935_bar"]).sum()),
        "close_evaluable_prior_touch_any": int(close_eval["prior_touch_any"].sum()),
        "close_evaluable_prior_touch_same": int(close_eval["prior_touch_same"].sum()),
        "close_evaluable_prior_touch_opp": int(close_eval["prior_touch_opp"].sum()),
        "close_eval_block_rows": int((close_eval["session_idx"] >= 32).sum()),
        "close_eval_block_dual_differ": int(
            (close_eval[close_eval["session_idx"] >= 32]["y_both_stop"] != close_eval[close_eval["session_idx"] >= 32]["y_both_target"]).sum()
        ),
        "close_incomplete_details": close_df[~close_df["complete_features"]][
            ["date", "symbol", "bar_start", "vwap_complete", "trail_price_complete", "vol_complete"]
        ].to_dict(orient="records"),
        "close_missing_label_details": close_df[close_df["y_both_stop"].isna()][
            ["date", "symbol", "bar_start", "label_status"]
        ].to_dict(orient="records"),
        "touch_total_rows": int(len(touch_df)),
        "touch_entry_at_open_count": int(touch_df["entry_at_open"].sum()),
        "touch_incomplete_count": int((~touch_df["complete_features"]).sum()),
        "touch_missing_ab_sf": int(touch_df["y_adv_before_both_stop"].isna().sum()),
        "touch_missing_aa_sf": int(touch_df["y_adv_after_both_stop"].isna().sum()),
    }

    report_payload = {"attrition": attrition, "extra": extra, "scenarios": scenarios}
    (DATA_DIR / "summary.json").write_text(json.dumps(report_payload, indent=2) + "\n")
    print(json.dumps(attrition, indent=2))
    print("Saved summary.json to", DATA_DIR / "summary.json")


if __name__ == "__main__":
    main()
