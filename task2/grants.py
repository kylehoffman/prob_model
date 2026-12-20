"""Local read-only checks. No SDK client, refresh, or environment loading."""
import json
import logging
import math
import os
import stat
import time
from contextlib import contextmanager
from pathlib import Path

SCANNER = Path.home() / '.orb_scanner' / 'schwab_token.json'
OBSERVER = SCANNER.with_name('prob_model_schwab_token.json')
PREFERENCES = 'https://api.schwabapi.com/trader/v1/userPreference'


class GrantError(ValueError):
    """Only fixed, operator-safe messages."""


class StaleGrant(GrantError):
    """A valid envelope with insufficient remaining lifetime."""


@contextmanager
def quiet_logs():
    previous = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        yield
    finally:
        logging.disable(previous)


def check_file(info, *, private=True):
    # The existing scanner owns its own mode policy. Never chmod it.
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or info.st_nlink != 1 or info.st_mode & 0o022
            or private and stat.S_IMODE(info.st_mode) != 0o600):
        raise GrantError('Unsafe credential file.')


def read_file(path, *, private=True):
    if path.resolve(strict=True) != path:
        raise GrantError('Unsafe credential path.')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, encoding='utf-8') as source:
        check_file(os.fstat(fd), private=private)
        return source.read()


def check_paths():
    # Check even dangling aliases before creating a new observer token.
    if (SCANNER == OBSERVER or SCANNER.is_symlink() or OBSERVER.is_symlink()
            or OBSERVER.parent.resolve(strict=True) != OBSERVER.parent):
        raise GrantError('Unsafe scanner or observer path.')


def validate(grant, role, *, min_remaining=0):
    try:
        token = grant['token']
        access, expiry = token['access_token'], token['expires_at']
        if (not isinstance(access, str) or not access or not access.isascii()
                or not access.isprintable() or ' ' in access
                or type(expiry) not in (int, float) or not math.isfinite(expiry)):
            raise ValueError
    except (KeyError, ValueError, TypeError, OverflowError):
        raise GrantError(f'Invalid {role} bearer or expiry.') from None
    remaining = expiry - time.time()
    if remaining <= 60:
        raise StaleGrant(f'{role} bearer expired or at most 60s remaining. No refresh attempted.')
    if remaining < min_remaining:
        raise StaleGrant('Insufficient grant lifetime. No refresh attempted.')
    return access


def _load(path, role, *, private, min_remaining=0):
    try:
        if private:
            check_paths()
        raw = read_file(path, private=private)
        grant = json.loads(raw)
    except (OSError, ValueError, RuntimeError):
        raise GrantError(f'Missing, unsafe or unreadable {role} grant.') from None
    return validate(grant, role, min_remaining=min_remaining)


def observer(*, min_remaining=0):
    return _load(OBSERVER, 'observer', private=True, min_remaining=min_remaining)


def pair():
    market = _load(SCANNER, 'scanner', private=False)
    stream = observer()
    if market == stream:
        raise GrantError('Scanner and observer bearers must differ.')
    return market, stream
