"""December 11 selection ceilings only. No target, provider or price access."""
from collections import Counter
from datetime import date
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent/'p6'))
from benchmark import read_pair
from common import DATA
from estimate import parse_roster, roster, symbol
from reference import BASE

day = date(2026, 12, 11)
prior = parse_roster(BASE.read_bytes())
rows, _ = roster(prior, prior, day)
why = {r['symbol']: r['reason'] for r in rows}
fixture = DATA/'rehearsal'
built, u, d = read_pair((fixture/'universe_schwab_c76989a6.parquet').read_bytes(),
                        (fixture/'scan_20261211_0852.csv').read_bytes())
assert built == day
for tag, frame in [('universe', u), ('coarse', d[d.passes_coarse]), ('final', d[d.passes_all])]:
    keys = list(map(symbol, frame.symbol))
    assert len(set(keys)) == len(keys)
    counts = Counter(why.get(s,'absent') for s in keys)
    print(tag,len(keys),dict(counts))
    for label, reasons in [('primary', {'pending'}), ('all stocks', {'pending','budget'}),
                           ('plus funds', {'pending','budget','fund_units_unknown'})]:
        n = sum(counts[k] for k in reasons)
        print(label,n,round(100*n/len(keys),2))
