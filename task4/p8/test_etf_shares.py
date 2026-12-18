"""Offline unit and fixture-integrity tests for Priority 8 ETF share logic."""
from __future__ import annotations

from datetime import date
import hashlib
import json
from pathlib import Path
import sys
import unittest

import pandas as pd

TASK4_DIR = Path(__file__).resolve().parents[1]
P8_DIR = Path(__file__).resolve().parent
REPO_DIR = TASK4_DIR.parents[1]

if str(TASK4_DIR) not in sys.path:
    sys.path.insert(0, str(TASK4_DIR))

from p8.sources_etf import (  # noqa: E402
    FLOOR_DOLLARS,
    evaluate_floor,
    parse_invesco_navs,
    parse_proshares_nav,
    parse_ssga_navhist,
    resolve_compatible_cap,
    select_ncsr_observation,
    select_sponsor_daily_observation,
)


class EtfShareRulesTest(unittest.TestCase):
    def test_future_and_same_day_publication_excluded(self) -> None:
        refresh = date(2026, 11, 6)
        future_rec = {
            "report_date": date(2026, 9, 30),
            "filing_date": date(2026, 11, 7),
            "shares": 100_000_000.0,
            "class_verified": True,
        }
        same_day_rec = {
            "report_date": date(2026, 8, 31),
            "filing_date": date(2026, 11, 6),
            "shares": 353_580_001.0,
            "class_verified": True,
        }

        res_future = select_ncsr_observation([future_rec], refresh)
        self.assertEqual(res_future["status"], "unknown")
        self.assertEqual(res_future["reason"], "future_or_same_day_filing")

        res_same_excluded = select_ncsr_observation([same_day_rec], refresh, allow_same_day=False)
        self.assertEqual(res_same_excluded["status"], "unknown")
        self.assertEqual(res_same_excluded["reason"], "future_or_same_day_filing")

        res_same_allowed = select_ncsr_observation([same_day_rec], refresh, allow_same_day=True)
        self.assertEqual(res_same_allowed["status"], "ok")
        self.assertTrue(res_same_allowed["same_day_used"])

        # Sponsor daily rows on or after refresh must never leak into selection.
        df = pd.DataFrame(
            [
                {"date": date(2026, 11, 6), "shares": 999.0, "nav": 10.0, "net_assets": 9990.0},
                {"date": date(2026, 11, 9), "shares": 888.0, "nav": 10.0, "net_assets": 8880.0},
            ]
        )
        sp_res = select_sponsor_daily_observation(df, target_date=date(2026, 11, 4), refresh_date=refresh)
        self.assertEqual(sp_res["status"], "unknown")
        self.assertEqual(sp_res["reason"], "future_or_same_day_filing")

    def test_missing_class_identity_abstains(self) -> None:
        rec = {
            "report_date": date(2026, 8, 31),
            "filing_date": date(2026, 11, 2),
            "shares": 1_270_852_760.0,
            "class_verified": False,
        }
        res = select_ncsr_observation([rec], date(2026, 11, 20))
        self.assertEqual(res["status"], "unknown")
        self.assertEqual(res["reason"], "missing_class_identity")

    def test_duplicate_conflict_and_revision_precedence(self) -> None:
        refresh = date(2026, 10, 15)
        r1 = {"report_date": date(2026, 6, 30), "filing_date": date(2026, 9, 3), "shares": 100.0, "class_verified": True, "form": "N-CSR"}
        r2 = {"report_date": date(2026, 6, 30), "filing_date": date(2026, 9, 3), "shares": 105.0, "class_verified": True, "form": "N-CSR"}

        conflict = select_ncsr_observation([r1, r2], refresh)
        self.assertEqual(conflict["status"], "unknown")
        self.assertEqual(conflict["reason"], "duplicate_or_revised_conflict")

        # Exact identical duplicate resolves cleanly
        dup_ok = select_ncsr_observation([r1, dict(r1)], refresh)
        self.assertEqual(dup_ok["status"], "ok")
        self.assertEqual(dup_ok["shares"], 100.0)

        # Pre-refresh amendment supersedes original; post-refresh amendment is excluded
        pre_amend = {"report_date": date(2026, 6, 30), "filing_date": date(2026, 9, 15), "shares": 102.0, "class_verified": True, "form": "N-CSR/A"}
        post_amend = {"report_date": date(2026, 6, 30), "filing_date": date(2026, 10, 20), "shares": 110.0, "class_verified": True, "form": "N-CSR/A"}
        rev = select_ncsr_observation([r1, pre_amend, post_amend], refresh)
        self.assertEqual(rev["status"], "ok")
        self.assertEqual(rev["shares"], 102.0)
        self.assertTrue(rev["revision_applied"])

        # Duplicate conflicting sponsor rows on same date abstain
        sp_df = pd.DataFrame(
            [
                {"date": date(2026, 10, 13), "shares": 1000.0, "nav": 50.0, "net_assets": 50000.0},
                {"date": date(2026, 10, 13), "shares": 1200.0, "nav": 50.0, "net_assets": 60000.0},
            ]
        )
        sp_conf = select_sponsor_daily_observation(sp_df, target_date=date(2026, 10, 13), refresh_date=refresh)
        self.assertEqual(sp_conf["status"], "unknown")
        self.assertEqual(sp_conf["reason"], "duplicate_or_revised_conflict")

    def test_split_alignment_and_unresolved_abstention(self) -> None:
        # SOXX-like: pre-split N-CSR shares + split-adjusted cached bar prior to Nov 5 3-for-1 split
        splits = [{"ex_date": date(2026, 11, 5), "ratio": 3.0, "verified": True}]
        res_soxx = resolve_compatible_cap(
            shares=61_500_000.0,
            shares_split_basis="as_of_measurement",
            shares_date=date(2026, 3, 31),
            price=582.82 / 3.0,
            price_volume=15_008_603,
            price_split_basis="adjusted_post_horizon",
            split_events=splits,
            t2_date=date(2026, 10, 7),
        )
        self.assertEqual(res_soxx["status"], "ok")
        self.assertAlmostEqual(res_soxx["price_aligned"], 582.82, places=6)
        self.assertAlmostEqual(res_soxx["shares_aligned"], 61_500_000.0, places=6)
        self.assertAlmostEqual(res_soxx["cap"], 61_500_000.0 * 582.82, delta=10.0)

        # Unadjusted period-end shares crossing a 2-for-1 forward split before t2_date -> shares doubled
        res_cross = resolve_compatible_cap(
            shares=100_000_000.0,
            shares_split_basis="as_of_measurement",
            shares_date=date(2026, 3, 31),
            price=60.0,
            price_volume=5_000_000,
            price_split_basis="raw_t2",
            split_events=[{"ex_date": date(2026, 4, 21), "ratio": 2.0, "verified": True}],
            t2_date=date(2026, 5, 1),
        )
        self.assertEqual(res_cross["shares_aligned"], 200_000_000.0)
        self.assertEqual(res_cross["cap"], 12_000_000_000.0)

        # Back-adjusted sponsor shares prior to split ex-date -> restored by dividing by split ratio
        res_adj = resolve_compatible_cap(
            shares=300_000_000.0,
            shares_split_basis="adjusted_post_horizon",
            shares_date=date(2026, 10, 7),
            price=582.82,
            price_volume=1000,
            price_split_basis="raw_t2",
            split_events=splits,
            t2_date=date(2026, 10, 7),
        )
        self.assertEqual(res_adj["shares_aligned"], 100_000_000.0)
        self.assertAlmostEqual(res_adj["cap"], 58_282_000_000.0, delta=1.0)

        # Unverified split abstains cleanly
        res_bad = resolve_compatible_cap(
            shares=61_500_000.0,
            shares_split_basis="as_of_measurement",
            shares_date=date(2026, 3, 31),
            price=194.27,
            price_volume=1000,
            price_split_basis="adjusted_post_horizon",
            split_events=[{"ex_date": date(2026, 11, 5), "ratio": 3.0, "verified": False}],
            t2_date=date(2026, 10, 7),
        )
        self.assertEqual(res_bad["status"], "unknown")
        self.assertEqual(res_bad["reason"], "unresolved_split")
        self.assertIsNone(res_bad["cap"])

    def test_stale_units(self) -> None:
        refresh = date(2026, 9, 28)
        # Exactly 180 days: 2026-04-01 -> 2026-09-28 is 180 days
        rec_180 = {"report_date": date(2026, 4, 1), "filing_date": date(2026, 6, 1), "shares": 100.0, "class_verified": True}
        rec_181 = {"report_date": date(2026, 3, 31), "filing_date": date(2026, 6, 1), "shares": 100.0, "class_verified": True}

        self.assertEqual(select_ncsr_observation([rec_180], refresh, max_age_days=180)["status"], "ok")
        res_181 = select_ncsr_observation([rec_181], refresh, max_age_days=180)
        self.assertEqual(res_181["status"], "unknown")
        self.assertEqual(res_181["reason"], "stale_units")
        self.assertEqual(select_ncsr_observation([rec_181], refresh, max_age_days=None)["status"], "ok")

        # Sponsor daily > 5 lag days is stale
        sp_df = pd.DataFrame([{"date": date(2026, 9, 10), "shares": 100.0, "nav": 50.0, "net_assets": 5000.0}])
        sp_stale = select_sponsor_daily_observation(sp_df, target_date=date(2026, 9, 24), refresh_date=refresh, max_lag_sessions=5)
        self.assertEqual(sp_stale["status"], "unknown")
        self.assertEqual(sp_stale["reason"], "stale_units")

    def test_missing_price_and_zero_volume(self) -> None:
        for bad_price, bad_vol in [(None, 1000), (0.0, 1000), (-5.0, 1000), (50.0, None), (50.0, 0)]:
            res = resolve_compatible_cap(
                shares=300_000_000.0,
                shares_split_basis="raw_t2",
                shares_date=date(2026, 10, 7),
                price=bad_price,
                price_volume=bad_vol,
                price_split_basis="raw_t2",
                split_events=[],
                t2_date=date(2026, 10, 7),
            )
            self.assertEqual(res["status"], "unknown")
            self.assertEqual(res["reason"], "missing_price")
            self.assertIsNone(res["cap"])
            self.assertIsNone(res["passes"])

    def test_exact_floor_equality(self) -> None:
        self.assertIs(evaluate_floor(float(FLOOR_DOLLARS)), True)
        self.assertIs(evaluate_floor(float(FLOOR_DOLLARS) - 0.01), False)
        self.assertIsNone(evaluate_floor(None))

        eq = resolve_compatible_cap(
            shares=100_000_000.0,
            shares_split_basis="raw_t2",
            shares_date=date(2026, 10, 7),
            price=100.0,
            price_volume=10_000,
            price_split_basis="raw_t2",
            split_events=[],
            t2_date=date(2026, 10, 7),
        )
        self.assertEqual(eq["cap"], 10_000_000_000.0)
        self.assertIs(eq["passes"], True)

        below = resolve_compatible_cap(
            shares=99_999_999.0,
            shares_split_basis="raw_t2",
            shares_date=date(2026, 10, 7),
            price=100.0,
            price_volume=10_000,
            price_split_basis="raw_t2",
            split_events=[],
            t2_date=date(2026, 10, 7),
        )
        self.assertEqual(below["cap"], 9_999_999_900.0)
        self.assertIs(below["passes"], False)

    def test_cached_sponsor_parsers_and_generated_outputs(self) -> None:
        xle = parse_ssga_navhist((P8_DIR / "data" / "probe_ssga_xle.xlsx").read_bytes())
        qld = parse_proshares_nav((P8_DIR / "data" / "probe_proshares_qld_nav.csv").read_bytes(), expected_ticker="QLD")
        qqqm = parse_invesco_navs((P8_DIR / "data" / "invesco_navs_cache.txt").read_bytes())
        self.assertGreater(len(xle), 5000)
        self.assertGreater(len(qld), 5000)
        self.assertGreater(len(qqqm), 2000)

        cov = pd.read_csv(P8_DIR / "coverage.csv")
        self.assertEqual(len(cov), 27)
        self.assertEqual(cov["symbol"].nunique(), 17)
        ok_1b = cov[cov["t1b_status"] == "ok"]
        self.assertTrue(bool(ok_1b["t1b_exploratory"].all()))
        self.assertTrue(bool(ok_1b["t1b_pub_unverified"].all()))
        vgt = cov[cov["symbol"] == "VGT"].iloc[0]
        self.assertEqual(vgt["t2n_status"], "unknown")
        self.assertEqual(vgt["t2n_reason"], "multi_class_pooled")
        self.assertEqual(vgt["t1a_status"], "ok")

        ncsr = pd.read_csv(P8_DIR / "ncsr_evidence.csv")
        self.assertEqual(len(ncsr), 24)
        self.assertTrue((ncsr["implied_ratio"].sub(1.0).abs() <= 0.01).all())

        manifest = json.loads((P8_DIR / "manifest.json").read_text("utf-8"))
        for entry in manifest["pinned_inputs"]:
            h = hashlib.sha256((REPO_DIR / entry["path"]).read_bytes()).hexdigest()
            self.assertEqual(h, entry["sha256"], msg=f"Hash drift on {entry['path']}")


if __name__ == "__main__":
    unittest.main()
