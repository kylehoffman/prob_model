"""Named transport for synthetic features. Only the model matrix is positional."""
from math import log1p
from typing import NamedTuple


class Features(NamedTuple):
    seconds_left: float
    side: int
    or_atr: float
    signed_vwap_atr: float
    log_open_rvol: float
    log_minute_rvol: float
    log_rvol_change: float
    extension_r: float


def current_features(engine, state, t):
    """Read named current-arm quantities at the key. Never name a sliced vector."""
    from prob_model.task2.core import CurrentState
    from prob_model.task2.inputs import MIN, S

    if (type(state) is not CurrentState or not engine.current or engine.clock.now != t
            or state.status != "ok" or state.vector is None or not engine.edges
            or state.side != engine.side or state.vwap is None or state.extension is None):
        raise ValueError("expected a complete current-arm press")
    volume = state.volume
    if None in (volume.opening, volume.minute, volume.change):
        raise ValueError("missing participation")
    high, low = engine.edges
    named = Features(
        seconds_left=(engine.start + 60*MIN - t)/S,
        side=state.side,
        or_atr=float((high-low)/engine.atr),
        signed_vwap_atr=state.vwap,
        log_open_rvol=log1p(volume.opening),
        log_minute_rvol=log1p(volume.minute),
        log_rvol_change=volume.change,
        extension_r=state.extension,
    )
    if named != state.vector:
        raise ValueError("observer vector disagrees with named current features")
    return named._asdict()
