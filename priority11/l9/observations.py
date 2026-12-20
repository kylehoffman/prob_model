"""L9 current observations. Capture from events and verify from independent RNG prefixes."""
from dataclasses import asdict
from decimal import Decimal

from prob_model.task2.inputs import MIN, S
from prob_model.priority11.baseline import start_ns
from prob_model.priority11.h1.morning import MS, stream
from .plan import SEED, STORE, multiplier, require, sha


def minutes(m):
    return sorted(set(range(5)).union(range(m-3, m+1)))


def capture(feed, start, t):
    """Project the actual received prefix. Task 2 keeps the first eligible revision."""
    m = (t-start)//MIN - 1
    needed = minutes(m)
    bars, revisions = {}, {}
    trade = None
    watermark = 0
    for event in feed:
        if event.received > t:
            break
        watermark += 1
        if event.kind == "trade":
            trade = event
            continue
        j, offset = divmod(event.at-start, MIN)
        if event.kind != "bar" or j not in needed or offset:
            continue
        b = event.value
        revisions[j] = revisions.get(j, 0) + 1
        if (j in bars or event.received < event.at+MIN or b.volume <= 0
                or not 0 < b.low <= b.close <= b.high):
            continue
        bars[j] = dict(start_ns=event.at, complete_ns=event.at+MIN, received_ns=event.received,
                       sequence=watermark, revision=revisions[j], shares=b.volume)
        if j < 5:
            bars[j].update(high=str(b.high), low=str(b.low))
    require(trade is not None and set(bars) == set(needed), "incomplete current observations")
    key = dict(t_ns=t, watermark=watermark, trade_ns=trade.at, received_ns=trade.received,
               entry=str(trade.value[0]), m=m, minutes=needed)
    return key, {str(j): bars[j] for j in needed}


def registered(base, t, entry, profile):
    """H1 has two prints per active minute and one unrevised bar.

    Reproduce only the counts through m and the ten opening prices. H1 draws
    *all* trade jitters before the first bar jitter. Advance the RNG over the
    unused draws, without constructing any future trade, bar or price path.
    """
    day, name = base.anchor, base.source.security
    start = start_ns(day)
    minute, within = divmod(t-start, MIN)
    m = minute-1
    require(4 <= m < 59, "invalid current clock")
    volume = stream(SEED, day, name, "volume")
    halt = volume.randint(15, 59) if volume.random() < .03 else 60
    require(minute < halt, "no current trade during halt")
    high = volume.random() < .5
    latency = stream(SEED, day, name, "latency")
    # Presses are at most one second after the 2s or 32s print. The bar
    # preceding either print arrived within 850ms of the minute boundary.
    index = 2*minute + int(within >= 32*S)
    trade = start + minute*MIN + (32 if index % 2 else 2)*S
    received = None
    for i in range(2*halt):
        delay = latency.randint(40, 650)*MS
        if i == index:
            received = trade + delay
    require(received is not None and received <= t <= trade+S, "stale or unavailable entry")
    needed = minutes(m)
    key = dict(t_ns=t, watermark=minute+index+1, trade_ns=trade, received_ns=received,
               entry=entry, m=m, minutes=needed)
    price = stream(SEED, day, name, "price")
    atr = price.choice((1, 2, 4, 6))
    price.choice((.035, .09))  # activity
    last, unit = Decimal(150), Decimal(atr)/100
    scale = multiplier(profile, str(day))
    bars = {}
    for j in range(m+1):
        if j >= 5:
            high = volume.random() < .5
        count = volume.randint(1800, 2400) if high else volume.randint(400, 800)
        at = start + j*MIN
        receipt = at+MIN+latency.randint(100, 850)*MS
        require(receipt <= t, "post-key bar")
        if j not in needed:
            continue
        bar = dict(start_ns=at, complete_ns=at+MIN, received_ns=receipt,
                   sequence=3*(j+1), revision=1, shares=count*scale)
        if j < 5:
            prices = []
            for _ in range(2):
                last += unit * price.choice((-1, 1)) * price.randint(1, 5)
                prices.append(last)
            bar.update(high=str(max(prices)), low=str(min(prices)))
        bars[str(j)] = bar
    return str(atr), key, bars


def collect(pool, base, atr, uid, key, bars):
    """One dated source per ticker-day and one record per selected minute."""
    stamp, name = str(base.anchor), base.source.security
    identity = f"{stamp}/{name}"
    if identity not in pool:
        pool[identity] = dict(session=stamp, source=asdict(base.source), atr=atr, bars={}, keys={})
    session = pool[identity]
    require(session["atr"] == atr and uid not in session["keys"], "conflicting current key")
    session["keys"][uid] = key
    for j, value in bars.items():
        require(session["bars"].setdefault(j, value) == value, "conflicting shared minute")


def binding(profile, request, history_digest, key, bars):
    # Bind exactly this prefix. Later requests may add bars to the pooled store.
    return sha([STORE, profile, request, history_digest, key, bars])


def compare(x, base, atr, key, bars):
    """Exact same-runtime comparison by name, before any outcome selection."""
    counts = {int(j): b["shares"] for j, b in bars.items()}
    require(set(counts) == set(minutes(key["m"])) and
            all(type(v) is int and 0 < v < 2**63 for v in counts.values()),
            "invalid current shares")
    logs = base.at(counts, key["m"]).features()
    require(logs is not None and
            (x.log_open_rvol, x.log_minute_rvol, x.log_rvol_change) == logs,
            "RVOL disagrees with received observations")
    high = max(Decimal(bars[str(i)]["high"]) for i in range(5))
    low = min(Decimal(bars[str(i)]["low"]) for i in range(5))
    edge = high if x.side == 1 else low
    extension = int(x.side)*(Decimal(key["entry"])-edge)/(Decimal("0.15")*Decimal(atr))
    require(high > low and x.or_atr == float((high-low)/Decimal(atr)) and
            extension >= 0 and x.extension_r == float(extension), "opening geometry mismatch")
