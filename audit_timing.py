"""Read-only timing audit of existing scanner boards. No outcomes are assigned."""
import datetime as dt
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from live_replay import load_boards  # noqa: E402


def main() -> None:
    counts = Counter()
    boards = load_boards(ROOT / "output", ROOT / "data/cache/bars")
    for day, hhmm, board, bars in boards:
        if not dt.date(2026, 7, 22) <= day <= dt.date(2026, 12, 15) or hhmm >= "0920":
            continue
        counts["boards"] += 1
        for row in board.itertuples():
            counts["candidates"] += 1
            g = bars.get(row.symbol)
            if g is None or not row.atr > 0:
                counts["no bars or ATR"] += 1
                continue
            minutes = g.set_index("ts")
            opening = minutes.between_time("09:30", "09:35", inclusive="left")
            if len(opening) != 5 or opening.index.has_duplicates or not (opening.volume > 0).all():
                counts["invalid OR"] += 1
                continue
            hi, lo = opening.high.max(), opening.low.min()
            if hi <= lo:
                counts["flat OR"] += 1
                continue
            post = minutes.between_time("09:35", "10:30", inclusive="left")
            touch = post[(post.high >= hi) | (post.low <= lo)]
            if touch.empty:
                counts["no observed touch"] += 1
                continue
            t, b = touch.index[0], touch.iloc[0]
            counts["observed first touch"] += 1
            if t.time() == dt.time(9, 35):
                counts["09:35 minute"] += 1
            if t.time() >= dt.time(10):
                counts["10:00 or later"] += 1
            if b.high >= hi and b.low <= lo:
                counts["touches both edges"] += 1
                continue
            d = 1 if b.high >= hi else -1
            edge = max(hi, b.open) if d == 1 else min(lo, b.open)
            r = Decimal("0.15") * Decimal(str(row.atr))
            moves = [d * (Decimal(str(p)) - Decimal(str(edge))) for p in (b.high, b.low)]
            reaches_target = max(moves) >= Decimal("1.5") * r
            if min(moves) <= -r or reaches_target:
                counts["one edge and spans a barrier"] += 1
            if reaches_target:
                counts["one edge and reaches target level"] += 1
    for key, n in sorted(counts.items()):
        print(f"{key}: {n}")


if __name__ == "__main__":
    main()
