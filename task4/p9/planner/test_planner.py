"""Run with unittest, or execute directly to dry-run the CLI on disposable fixtures."""
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager
from dataclasses import asdict, replace
from datetime import date
from pathlib import Path

if __package__:
    from .planner import Identity, Policy, plan
else:
    from planner import Identity, Policy, plan

HERE = Path(__file__).resolve().parent
D = date.fromisoformat
FRI, MON = D("2026-11-27"), D("2026-11-30")
FEEDS = [Policy("alpha", "raw", "v1"), Policy("beta", "raw", "v1")]
HEADER = b"symbol,passes_all,feed,atr\n"


def name(day, stamp="0850"):
    return f"scan_{day:%Y%m%d}_{stamp}.csv"


def board(*symbols):
    return HEADER + "".join(f"{s},True,schwab,1.2300\n" for s in symbols).encode()


def identity(symbol, **changes):
    row = Identity("s-" + symbol, "l-" + symbol, symbol,
                   {"alpha": symbol + ".A", "beta": symbol + ".B"},
                   "map1", "raw", D("2026-01-01"), None)
    return replace(row, **changes)


def fixture():
    rename = D("2026-11-20")
    scans = {
        name(FRI, "0800"): board("X").replace(b"schwab", b"other"),
        name(FRI): board("NEW", "B", "C", "D", "E", "GAP", "Z", "CLASH", "F", "DUP", "")
        + b"DUP,False,schwab,5\nBAD,True,schwab,NaN\n",
        name(FRI, "0900"): board("LATER"),
        name(MON): board("NEW", "B", "C", "D", "E", "GAP"),
    }
    rows = [identity(s) for s in "BCDE"] + [
        identity("OLD", security="s-NEW", listing="l-NEW", valid_to=rename),
        identity("NEW", version="map2", valid_from=rename),
        identity("GAP", valid_to=D("2026-11-18")),
        identity("GAP", valid_from=D("2026-11-19")),
        identity("F", basis="split"),
        identity("CLASH"), identity("OTHER", aliases=identity("CLASH").aliases),
    ]
    return scans, rows


@contextmanager
def demo_command():
    scans, rows = fixture()
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        for filename, data in scans.items():
            (Path(tmp) / filename).write_bytes(data)
        mapping = Path(tmp) / "synthetic.json"
        mapping.write_text(json.dumps({"synthetic": True, "identities": [asdict(r) for r in rows]},
                                      default=str), encoding="utf-8")
        yield [sys.executable, "-B", str(HERE / "planner.py"), "--date", str(FRI),
               "--date", str(MON), "--synthetic-boards", tmp, "--identity-map", str(mapping),
               "--policy", "alpha", "raw", "v1", "--policy", "beta", "raw", "v1"]


def single(rows, day=MON, csv=None, policies=FEEDS[:1]):
    return plan([day], {name(day): board("A") if csv is None else csv}, rows, policies)


class Offline(unittest.TestCase):
    def test_selection_and_row_denominator(self):
        scans = {name(FRI, "0800"): HEADER, name(FRI, "0810"): b"wrong,header\n",
                 name(FRI, "0820"): board("X") + b"Y,False,other,1\n",
                 name(FRI, "0830"): board("X") + b"Y,true,schwab,1\n",
                 name(FRI): board("A", "B", "B", "C", "") + b"C,False,schwab,1\n"
                 + b"".join(b"X,True,schwab," + a + b"\n" for a in (b"0", b"-1", b"Inf", b"oops", b"")),
                 name(FRI, "0919"): board("LATER"), name(MON, "0920"): board("A")}
        result = plan([FRI, MON], scans, [], FEEDS[:1])
        first = result.boards[FRI]
        self.assertEqual(first.name, name(FRI))
        self.assertEqual((first.rows, first.passes), (11, 10))
        self.assertEqual(str(first.candidates[0].atr), "1.2300")
        self.assertEqual(result.summary()["board_issues"],
                         dict(invalid_board=4, missing_board=1, duplicate_symbol=3,
                              invalid_atr=5, missing_symbol=1))
        self.assertEqual(result.summary()["current_exclusions"], {"missing_identity": 1})
        self.assertFalse(result.windows)

    def test_no_pass_is_still_a_board(self):
        scans = {name(MON): board("A").replace(b"True", b"False"), name(MON, "0919"): board("A")}
        result = plan([MON], scans, [identity("A")], FEEDS)
        self.assertEqual(result.boards[MON].name, name(MON))
        self.assertFalse(result.windows)

    def test_calendar_and_dst(self):
        rows = [identity("A")]
        holiday = single(rows, D("2026-11-26"))
        self.assertEqual(holiday.summary()["board_issues"], {"not_session": 1})
        self.assertFalse(holiday.windows)
        result = single(rows)
        self.assertEqual(result.boards[MON].prior, tuple(date(2026, 11, i) for i in
                         (6, 9, 10, 11, 12, 13, 16, 17, 18, 19, 20, 23, 24, 25, 27)))
        dst = single(rows, D("2026-11-02"))
        windows = {w.session: w for w in dst.windows if w.kind == "minute"}
        self.assertEqual(len(windows), 16)
        for session, hour in [("2026-10-30", 13), ("2026-11-02", 14)]:
            w = windows[session]
            self.assertEqual(w.start_ns % (86400 * 10**9), (hour * 3600 + 1800) * 10**9)
            self.assertEqual(w.end_ns - w.start_ns, 3600 * 10**9)

    def test_union_rename_and_missing_baseline(self):
        result = plan([FRI, MON], *fixture(), FEEDS)
        summary = result.summary()
        self.assertEqual(summary["planned_windows"], {
            "minute": dict(requested=380, distinct=202, reused=178, shared=178),
            "trades": dict(requested=24, distinct=24, reused=0, shared=0),
            "quotes": dict(requested=8, distinct=8, reused=0, shared=0)})
        self.assertEqual(summary["earliest_warmup"], "2026-11-05")
        self.assertEqual(summary["baseline_complete"], 20)
        self.assertEqual(summary["baseline_incomplete"], 4)
        self.assertEqual(summary["current_exclusions"],
                         dict(missing_identity=2, price_basis_conflict=2, ambiguous_alias=2))
        for feed in FEEDS:
            for day in (FRI, MON):
                self.assertEqual(result.support[day, 6, feed].gaps,
                                 {D("2026-11-18"): "missing_identity"})
                self.assertEqual(result.boards[day].quotes, {1, 3})
            bars = {w.session: w for w in result.windows
                    if w.kind == "minute" and w.security == "s-NEW" and w.policy == feed}
            self.assertEqual(bars["2026-11-19"].alias, identity("OLD").aliases[feed.feed])
            self.assertEqual(bars["2026-11-20"].alias, identity("NEW").aliases[feed.feed])
            self.assertEqual(result.windows[bars[str(FRI)]], [(FRI, 1, feed), (MON, 1, feed)])

    def test_exact_baseline_selectors(self):
        result = plan([MON], *fixture(), FEEDS)
        for feed in FEEDS:
            supported = result.support[MON, 1, feed]
            for slot, expected in [(None, (0, 1, 2, 3, 4)), (5, (5,)), (59, (59,))]:
                inputs = supported.baseline(slot)
                self.assertEqual(tuple(D(w.session) for w, _ in inputs), result.boards[MON].prior)
                for w, slots in inputs:
                    self.assertEqual((w.policy, w.kind, slots), (feed, "minute", expected))
                    self.assertIn((MON, 1, feed), result.windows[w])
            with self.assertRaises(ValueError):
                supported.baseline(60)
            incomplete = result.support[MON, 6, feed]
            self.assertIsNone(incomplete.baseline())
            self.assertIsNone(incomplete.baseline(5))
            self.assertEqual([D(w.session) for w in incomplete.history],
                             [d for d in result.boards[MON].prior if d != D("2026-11-18")])

    def test_reuse_and_overlaps(self):
        current = identity("A", valid_from=MON)
        for old, reason in [
            (identity("A", security="unrelated", valid_to=MON), "identity_reuse"),
            (identity("A", listing="different", valid_to=MON), "listing_change"),
            (identity("A", basis="split", valid_to=MON), "price_basis_conflict"),
            (identity("A", aliases={}, valid_to=MON), "missing_alias"),
        ]:
            result = single([current, old])
            self.assertEqual(result.summary()["prior_gaps"], {reason: 15})
            self.assertEqual(len(result.windows), 3)
        for other in (identity("A"), identity("Z", security="s-A"), identity("Z", listing="l-A")):
            result = single([identity("A"), other])
            self.assertEqual(result.summary()["current_exclusions"], {"ambiguous_identity": 1})
            self.assertFalse(result.windows)

    def test_price_basis_and_no_quote_backfill(self):
        csv = b"symbol,passes_all,feed,atr,atr_basis\nA,True,schwab,3,split\n"
        self.assertFalse(single([identity("A")], csv=csv).windows)
        csv = board("A", "B", "C", "D", "E")
        rows = [identity(s) for s in "ABCDE"]
        first = single(rows, csv=csv)
        selected, = first.boards[MON].quotes
        del rows[selected - 1]
        second = single(rows, csv=csv)
        self.assertEqual(second.boards[MON].quotes, {selected})
        self.assertEqual(second.summary()["planned_windows"]["quotes"]["distinct"], 0)

    def test_disjoint_keys_and_feed_specific_ambiguity(self):
        rows = [identity("A", aliases={"alpha": "same", "beta": "same"})]
        result = single(rows, policies=FEEDS)
        self.assertEqual(len({w.key for w in result.windows}), 36)
        w = next(iter(result.windows))
        self.assertEqual(len({w.key, replace(w, mapping_version="map2").key,
                              replace(w, policy=replace(w.policy, version="v2")).key,
                              replace(w, policy=replace(w.policy, adjustment="split")).key}), 4)
        rows.append(identity("X", aliases={"beta": "same"}))
        result = single(rows, policies=FEEDS)
        self.assertEqual({w.policy for w in result.windows}, {FEEDS[0]})
        self.assertEqual(result.support[MON, 1, FEEDS[1]].excluded, "ambiguous_alias")

    def test_repeat_and_future_suffix(self):
        scans, rows = fixture()
        earlier = plan([FRI], {name(FRI): scans[name(FRI)]}, rows, FEEDS)
        later_rows = rows + [identity("B", valid_from=MON)]
        later = plan([FRI, MON], {name(FRI): scans[name(FRI)], name(MON): scans[name(MON)]},
                     later_rows, FEEDS)
        self.assertEqual(earlier.boards[FRI], later.boards[FRI])
        self.assertEqual(earlier.support, {k: v for k, v in later.support.items() if k[0] == FRI})
        self.assertEqual(earlier.windows, {w: old for w, uses in later.windows.items()
                                           if (old := [u for u in uses if u[0] == FRI])})
        self.assertEqual(plan([FRI, MON], scans, rows, FEEDS),
                         plan([MON, FRI, FRI], scans, reversed(rows), reversed(FEEDS)))

    def test_cli_repeat_and_aggregate_only(self):
        with demo_command() as cmd:
            output = subprocess.check_output(cmd)
            self.assertEqual(output, subprocess.check_output(cmd))
        self.assertEqual(json.loads(output), plan([FRI, MON], *fixture(), FEEDS).summary())
        for value in (b"1.2300", b"NEW", b"schwab", b"alpha", b"scan_"):
            self.assertNotIn(value, output)

    def test_cli_rejects_unmarked_or_ambiguous_map(self):
        with demo_command() as cmd:
            mapping = Path(cmd[cmd.index("--identity-map") + 1])
            for bad in ('{"identities":[]}', '{"synthetic":true,"identities":[],"identities":[]}'):
                mapping.write_text(bad, encoding="utf-8")
                result = subprocess.run(cmd, capture_output=True)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")


if __name__ == "__main__":
    if sys.argv[1:] == ["--demo"]:
        with demo_command() as command:
            subprocess.run(command, check=True)
    else:
        unittest.main()
