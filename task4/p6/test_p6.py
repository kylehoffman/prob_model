"""Offline tests. Never connect to the VM, API providers or the live cache."""
import argparse
import base64
from contextlib import redirect_stdout
from datetime import date, datetime, timedelta
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

import benchmark
from benchmark import capture, compare, load_target, read_pair
from common import DATA, ET, HERE, digest, encode, seal, sealed
from estimate import FLOOR, choose, predict, price_day, roster, symbol
from filings import cover
import p6
from reference import Cache, event_flags, prepare


DAY = date(2026, 12, 18)
LAG = "2026-12-16"
TIME = datetime(2026, 12, 18, 13, tzinfo=ET)
FACT = dict(units=100_000_000, ratio=1, period="2026-09-30", filed="2026-11-04", basis="common")
BAR = dict(c=100, v=1, t=LAG+"T05:00:00Z")


def listing(s, **extra):
    return dict(symbol=s, name=s+" Company", exchange="NYSE", assetType="Stock",
                status="Active", ipoDate="2019-01-01", delistingDate="null") | extra


def sample(symbols, **overrides):
    records = [listing(s) for s in symbols]
    rows, missing = roster(records, records, DAY)
    return dict(day=str(DAY), price_day=LAG, rows=rows, disappeared=missing, block=0,
                facts={s: FACT for s in symbols}, bars={s: [BAR] for s in symbols},
                events={s: [] for s in symbols}, references={}) | overrides


def decide(s="TESTX", **changes):
    return predict(sample([s], facts={s: FACT | changes}))[0]


def pair(built=DAY, cap=FLOOR, feed="schwab"):
    u = pd.DataFrame(dict(symbol=["AAA","BBB","CCC"], built_at=[str(built)]*3,
                          market_cap=[cap, FLOOR, FLOOR*2], is_etf=[False]*3, exchange=["NYSE"]*3))
    d = pd.DataFrame(dict(symbol=["AAA","BBB"], market_cap=[cap, FLOOR], feed=[feed]*2,
                    quote_last=[100.,100.], quote_prior_close=[98.,98.], quote_volume=[150000]*2,
                    passes_coarse=[True]*2, passes_all=[True]*2, last_pm_price=[100.]*2,
                    gap_pct=[2.]*2, gap_pct_abs=[2.]*2, atr=[1.]*2, atr_pct=[1.]*2,
                    pm_volume=[150000]*2, pm_dollar_volume=[15000000]*2, adv=[700000]*2,
                    rvol=[3.]*2))
    return u.to_parquet(index=False), d.to_csv(index=False).encode()


def packet(built=DAY):
    u, d = pair(built)
    pins = {path: sha for sha, path in (line.split("  ") for line in
            (HERE/"SOURCES.sha256").read_text().splitlines()) if path.startswith(("config/", "src/"))}
    return dict(parquet=base64.b64encode(u), csv=base64.b64encode(d), host="orb-vm",
                day=str(DAY), scan="scan_20261218_0850.csv", pins=pins, revision="a"*40,
                subject="VM scan 2026-12-18 scan_20261218_0850.csv",
                scan_time=TIME.replace(hour=8, minute=52).timestamp(),
                committed=TIME.replace(hour=8, minute=53).timestamp(),
                cache_time=datetime.combine(built, TIME.replace(hour=1).timetz()).timestamp())


def markup():
    return """
    <ix:nonNumeric name="dei:TradingSymbol" contextRef="x">ZZ-B</ix:nonNumeric>
    <ix:nonNumeric name="dei:Security12bTitle" contextRef="x">Class B Common Stock</ix:nonNumeric>
    <xbrli:unit id="s"><xbrli:measure>xbrli:shares</xbrli:measure></xbrli:unit>
    """ + "".join(f"""
    <xbrli:context id="{cls}"><xbrli:identifier>123</xbrli:identifier>
    <xbrli:instant>2026-10-01</xbrli:instant>
    <xbrldi:explicitMember>us-gaap:CommonClass{cls}Member</xbrldi:explicitMember></xbrli:context>
    <ix:nonFraction unitRef="s" name="dei:EntityCommonStockSharesOutstanding"
       scale="6" contextRef="{cls}">{count}</ix:nonFraction>""" for cls,count in [("A",888),("B",123)])


class Rules(unittest.TestCase):
    def test_episodes_and_punctuation(self):
        original = [listing("OLD"), listing("USE"), listing("ZZ/B")]
        rows, lost = roster([listing("USE", ipoDate="2026-10-01"), listing("ZZ-B"),
                             listing("ZZ.B"), listing("DEL", delistingDate=str(DAY)),
                             listing("BAD-WS"), listing("NEW", ipoDate="2026-12-17")], original, DAY)
        self.assertEqual(lost, ["OLD"])
        self.assertEqual([r["reason"] for r in rows], ["episode_changed", "duplicate", "duplicate",
                          "delisted", "issue_suffix", "ipo_after_price"])
        self.assertEqual(symbol("ZZ/B"), "ZZ.B")

    def test_venue_and_funds(self):
        rows, _ = roster([listing("FUND", assetType="ETF"), listing("GLD", assetType="ETF"),
                          listing("OTHER", exchange="BATS")], [], DAY)
        self.assertEqual([x["reason"] for x in rows], ["fund_units_unknown", "pending", "venue"])
        inputs = sample(["GLD"], rows=rows, facts={"GLD": FACT | {"basis": "trust"}})
        self.assertEqual(predict(inputs)[1]["state"], "included")
        for weak in ("issued","net_assets","includes_treasury"):
            self.assertEqual(decide(basis=weak)["reason"], "weak_basis")

    def test_sampling_blocks(self):
        names = [listing("Z"+chr(65+i//26)+chr(65+i%26)) for i in range(160)]
        def block(data, k):
            return {r["symbol"] for r in roster(data, [], DAY, k)[0] if r["reason"] == "pending"}
        self.assertEqual(len(block(names, 0)), 128)
        self.assertEqual(block(names, 0), block(names[::-1], 0))
        self.assertFalse(block(names, 0) & block(names, 1))
        self.assertEqual(len(block(names, 1)), 32)

    def test_prepublication_and_age(self):
        self.assertEqual(decide(filed=str(DAY))["state"], "unknown")
        for age, state in [(180, "included"), (181, "unknown")]:
            self.assertEqual(decide(period=str(DAY-timedelta(days=age)))["state"], state)
        self.assertEqual(choose([FACT, FACT | {"units": 1}], DAY)["reason"], "conflicting_units")
        self.assertEqual(choose([FACT, FACT | {"units": 1, "filed": str(DAY)}], DAY), FACT)
        self.assertEqual(price_day(date(2026,12,1)), date(2026,11,27))

    def test_raw_prices(self):
        for prices in ([], [BAR,BAR], [BAR | {"c": 0}], [BAR | {"v": 0}],
                       [BAR | {"t": "2026-12-17"}], [BAR | {"c": float("nan")}] ):
            self.assertEqual(predict(sample(["AAA"], bars={"AAA": prices}))[0]["state"], "unknown")

    def test_floor_class_and_ratio(self):
        self.assertEqual(decide()["cap"], FLOOR)
        self.assertEqual(decide()["state"], "included")
        self.assertEqual(decide(units=99_999_999)["state"], "excluded")
        self.assertEqual(decide(basis="class", units=99_999_999)["state"], "unknown")
        self.assertTrue(decide(basis="class")["lower_bound"])
        self.assertEqual(decide("BABA", basis="foreign", units=800_000_000, ratio=8)["cap"], FLOOR)
        self.assertEqual(decide("BABA", ratio=1)["reason"], "incompatible_units")

    def test_split_and_event_dates(self):
        def flags(t):
            return event_flags({"corporate_actions":{"forward_splits":[{"symbol":"AAA","ex_date":t}]}},
                               ["AAA"], "2026-06-21", str(DAY))
        for events, state in [(flags(LAG),"unknown"), (flags("2025-01-01"), "included"), ({}, "unknown")]:
            self.assertEqual(predict(sample(["AAA"], events=events))[0]["state"], state)

    def test_filing_link_and_class(self):
        def parse(text):
            return cover(text, "ZZ.B", 123, "2026-11-01", "acc", DAY)
        self.assertEqual(parse(markup())["units"], 123_000_000)
        self.assertEqual(parse(markup())["basis"], "class")
        for source in [markup().replace("ZZ-B","ZZ-A"), markup().replace("xbrli:shares","iso4217:USD"),
                       markup().replace(">123</xbrli",">456</xbrli")]:
            self.assertIn("reason", parse(source))


class Workflow(unittest.TestCase):
    def setUp(self):
        DATA.mkdir(exist_ok=True)

    def test_cache_resume_and_budget(self):
        with tempfile.TemporaryDirectory(dir=DATA) as td, patch("reference.now", return_value=TIME), \
                patch("reference.time.sleep"):
            cache = Cache(Path(td), True)
            url = "https://data.sec.gov/example.json"
            with patch.object(cache.opener, "open", return_value=io.BytesIO(b'{"ok":true}')):
                self.assertTrue(cache.sec(url)["ok"])
            restored = Cache(Path(td), False)
            self.assertTrue(restored.sec(url)["ok"])
            self.assertEqual(restored.count["sec"], 1)
            self.assertEqual(restored.hits["sec"], 1)
            with self.assertRaises(ValueError):
                restored.sec(url+"other")
            restored.fetch = True
            restored.count["sec"] = 320
            with self.assertRaisesRegex(ValueError, "budget"):
                restored.sec(url+"other")
            with patch("reference.now", return_value=TIME.replace(hour=9)):
                with self.assertRaisesRegex(ValueError, "noon"):
                    restored.request("alpaca", url)


    def test_independent_and_bound(self):
        inputs = sample(["AAA", "BBB", "EXTRA", "LOW"])
        inputs["facts"]["BBB"] = {"reason": "unmapped"}
        inputs["facts"]["LOW"] = FACT | {"units": 90_000_000}
        original = digest(encode(predict(inputs)))
        for cap, error in [(FLOOR, 0), (2*FLOOR, .5)]:
            _, u, d = read_pair(*pair(cap=cap))
            summary, records = compare(inputs, predict(inputs), u, d)
            self.assertEqual(summary["membership"]["precision"], .5)
            self.assertEqual(summary["membership"]["recall"], 1/3)
            self.assertEqual(summary["median_p95"], [error, error])
            self.assertEqual(summary["funnel"]["final"]["lost"], 1)
            self.assertEqual(summary["possible_added_candidates"], [0,1])
            self.assertEqual(summary["near_predicted_below"], 1)
            self.assertEqual(summary["universe_without_scan"], 1)
            self.assertEqual(summary["scanner_replay"]["final_mismatches"], 0)
            u.at["AAA","exchange"] = "NASDAQ"
            d.at["BBB","passes_all"] = False
            changed, _ = compare(inputs, predict(inputs), u, d)
            self.assertEqual(changed["membership"]["matches"], 0)
            self.assertEqual(changed["scanner_replay"]["final_mismatches"], 1)
            self.assertEqual(digest(encode(predict(inputs))), original)

    def test_flip_and_undefined_precision(self):
        inputs = sample(["AAA"], facts={"AAA": FACT | {"units": 98_000_000}})
        _, u, d = read_pair(*pair())
        summary, _ = compare(inputs, predict(inputs), u, d)
        self.assertIsNone(summary["membership"]["precision"])
        self.assertEqual(summary["threshold_flips"], 1)

    def test_reject_invalid_snapshots(self):
        with self.assertRaises(ValueError):
            read_pair(*pair(feed="synthetic"))
        with self.assertRaises(ValueError):
            read_pair(pair()[0], pair(cap=2*FLOOR)[1])
        with patch.object(benchmark, "now", return_value=TIME), tempfile.TemporaryDirectory(dir=DATA) as td:
            for bad in [packet(date(2026,12,11)), packet() | {"subject":"replay"},
                        packet() | {"scan":"scan_20261218_0920.csv"},
                        packet() | {"cache_time":TIME.timestamp()}]:
                with self.assertRaises(ValueError):
                    capture(bad, DAY, Path(td))
            self.assertFalse((Path(td)/"target.json").exists())

    def test_offline_end_to_end(self):
        class Fake:
            refs = {}
            def request(self, source, url, params):
                if source == "av":
                    return b"symbol,name,exchange,assetType,ipoDate,delistingDate,status\nAAA,AAA,NYSE,Stock,2019-01-01,null,Active\n"
                if url.endswith("bars"):
                    return encode({"bars":{"AAA":[BAR]}})
                return encode({"corporate_actions":{}})
            def sec(self, url):
                raise AssertionError("unexpected request")
        with patch("reference.evidence", return_value={"AAA": FACT}), patch("reference.BASE") as base:
            base.read_bytes.return_value = Fake().request("av", "", {})
            inputs = prepare(Fake(), DAY)
        with tempfile.TemporaryDirectory(dir=DATA) as td, patch.object(benchmark, "now", return_value=TIME), \
                patch.object(p6, "now", return_value=TIME), patch.object(p6, "DATA", Path(td)), \
                patch.object(p6, "pins", return_value="code"), redirect_stdout(io.StringIO()):
            target = Path(td)/"benchmark"
            folder = Path(td)/"reference"/str(DAY)/"primary"
            capture(packet(), DAY, target)
            seal(folder, "inputs", inputs | {"code":"code","plan":p6.PLAN})
            def run(step):
                p6.run(argparse.Namespace(day=DAY, block=0, step=step))
            with patch.object(benchmark, "load_target", side_effect=lambda day: load_target(day,target)):
                with self.assertRaises(FileNotFoundError):
                    run("compare")
                run("predict")
                run("compare")
                summary, _ = sealed(Path(td)/"comparison"/str(DAY)/"primary","summary")
                self.assertEqual(summary["membership"]["matches"], 1)
                for path in [folder/"predictions.json", target/str(DAY)/"scan.csv"]:
                    raw = path.read_bytes()
                    path.chmod(0o600)
                    path.write_bytes(raw+b" ")
                    with self.assertRaises(ValueError):
                        run("compare")
                    path.write_bytes(raw)


if __name__ == "__main__":
    unittest.main()
