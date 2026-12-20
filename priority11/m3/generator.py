"""Generated label source. Only this module uses private outcomes to censor."""
from collections import Counter, defaultdict

from prob_model.priority10 import power
from prob_model.task2.inputs import MIN
from prob_model.priority11.h1.morning import acquire, source, stream
from prob_model.priority11.labels import fake_path
from .evidence import by_path, read, shared_orders
from .replay import SEED, PROCESS, mornings, tape_for


def hard_later(batch, private):
    for pair in batch:
        n = pair.press.diag.number
        y = private[pair.press.uid].y
        if n is not None and n > 1 and y in (0, 1):
            a, b = power.losses([pair.locked, pair.baseline], [y, y])[:, 2]
            if a > b:
                return True
    return False


def tied_paths(pins, trades, window, requests):
    """Enumerate both permutations of one additional pair of unordered prints."""
    at = max(r["t_ns"] for r in requests) + 1
    if at >= window[1] or any(t == at for t, _ in trades):
        raise ValueError("unsupported tie")
    tied = [[at, "1"], [at, "1000"]]
    path = fake_path(pins, trades + tied, [window])
    original, _ = read(requests, path)
    if any(e.y is None and e.reason != "ambiguous_same_timestamp_order"
           for e in original.values()):
        raise ValueError("unsupported uncertainty")
    variants = {}
    for name, order in (("low_first", tied), ("high_first", tied[::-1])):
        rows = trades + [dict(ts_ns=t, price=p, seq=i) for i, (t, p) in enumerate(order)]
        variants[name], _ = read(requests, fake_path(pins, rows, [window]))
    conventions = shared_orders(original, list(variants.values()))
    return original, variants, conventions


def generate(days, pairs, *, reveal=False):
    groups = by_path(pairs)
    arms, issues, impossible = defaultdict(dict), Counter(), defaultdict(list)
    for day, past in mornings(days):
        for name in past[day]:
            key = str(day), name
            batch = groups.get(key)
            if not batch:
                continue
            req = [p.press.request() for p in batch]
            tape, _ = tape_for(day, past, name)
            pins = source(PROCESS, SEED, *key)
            window = tape.start + 5*MIN, tape.start + 60*MIN
            trades = [[p.at, str(p.price)] for p in tape.prints if p.at >= window[0]]
            complete = fake_path(pins, trades, [window])
            if reveal:
                arms["complete"].update(read(req, complete)[0])
                continue

            # Return only visible evidence. No private label in either outage,
            # no trading path or per-ID censoring criterion in the report.
            def draw(tag):
                return stream(SEED, day, name, tag)

            blank = fake_path(pins, [], [])
            independent = acquire(pins, tape, draw("acquisition"))
            lost = hard_later(batch, read(req, complete)[0])
            for arm, path in (("independent", independent),
                              ("random10", blank if draw("m3-independent").random() < .10 else complete),
                              ("selective", blank if lost else complete)):
                observed, notes = read(req, path)
                arms[arm].update(observed)
                issues.update(f"{arm}/{issue}" for issue in notes)
            if draw("m3-tie").random() < .05:
                original, variants, conventions = tied_paths(pins, trades, window, req)
                arms["tie"].update(original)
                for k, alt in (variants | conventions).items():
                    if alt is None:
                        impossible[k].append(key)
                    else:
                        arms[k].update(alt)
            else:
                unchanged = read(req, complete)[0]
                for k in ("tie", "low_first", "high_first", "target_first", "stop_first"):
                    arms[k].update(unchanged)
    # Never remove just the difficult paths from a convention.
    for name in impossible:
        arms.pop(name, None)
    return dict(arms), dict(issues), dict(impossible)
