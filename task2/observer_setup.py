"""Explicit local browser grant for the observer app only."""
import argparse
import json
import os
import secrets
import sys
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path

from . import grants
from .grants import GrantError

SETTINGS = Path(__file__).resolve().parents[1] / '.env.schwab-observer'
CLIENT_ID = 'ORB_OBSERVER_SCHWAB_CLIENT_ID'
CLIENT_SECRET = 'ORB_OBSERVER_SCHWAB_CLIENT_SECRET'
CALLBACK = 'https://127.0.0.1:8183'


def _settings():
    if SETTINGS in (grants.SCANNER, grants.OBSERVER):
        raise GrantError('Unsafe observer settings path.')
    fields = {}
    for line in grants.read_file(SETTINGS).splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        name, separator, value = line.partition('=')
        name, value = name.strip(), value.strip()
        if (not separator or name not in (CLIENT_ID, CLIENT_SECRET) or name in fields
                or not value or value[0] in ('"', "'")
                or any(not 33 <= ord(c) <= 126 for c in value)):
            raise GrantError('Invalid observer settings.')
        fields[name] = value
    if len(fields) != 2:
        raise GrantError('Missing observer settings.')
    return fields[CLIENT_ID], fields[CLIENT_SECRET]


@contextmanager
def _silent_sdk():
    # The SDK prints the authorization URL even with interactive=False.
    # Silence inherited descriptors too (local callback server and browser).
    with grants.quiet_logs(), open(os.devnull, 'w') as sink:
        sys.stdout.flush()
        sys.stderr.flush()
        stdout, stderr = os.dup(1), os.dup(2)
        try:
            os.dup2(sink.fileno(), 1)
            os.dup2(sink.fileno(), 2)
            with redirect_stdout(sink), redirect_stderr(sink):
                yield
        finally:
            os.dup2(stdout, 1)
            os.dup2(stderr, 2)
            os.close(stdout)
            os.close(stderr)


def _destination(directory):
    grants.check_paths()
    path = grants.OBSERVER
    if (path.name != 'prob_model_schwab_token.json' or path.parent != grants.SCANNER.parent
            or not os.path.samestat(os.fstat(directory), path.parent.stat())):
        raise GrantError('Unsafe observer destination.')
    try:
        info = os.stat(path.name, dir_fd=directory, follow_symlinks=False)
    except FileNotFoundError:
        return None
    grants.check_file(info)
    return info.st_dev, info.st_ino, info.st_ctime_ns


def _install(directory, previous, grant):
    grants.validate(grant, 'observer')
    data = json.dumps(grant, allow_nan=False)
    name = grants.OBSERVER.name
    temporary = '.observer-' + secrets.token_hex(16)
    if _destination(directory) != previous:
        raise GrantError('Observer destination changed during setup.')
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 0o600, dir_fd=directory)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as target:
            os.fchmod(fd, 0o600)
            target.write(data)
            target.flush()
            os.fsync(fd)
        if _destination(directory) != previous:
            raise GrantError('Observer destination changed during setup.')
        if previous is None:
            # Atomic create without overwriting a concurrent first grant.
            os.link(temporary, name, src_dir_fd=directory, dst_dir_fd=directory)
        else:
            os.replace(temporary, name, src_dir_fd=directory, dst_dir_fd=directory)
    finally:
        try:
            os.unlink(temporary, dir_fd=directory)
        except FileNotFoundError:
            pass


def setup(replace=False):
    grants.check_paths()
    key, secret = _settings()
    directory = os.open(grants.OBSERVER.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(directory)
        if info.st_uid != os.getuid() or info.st_mode & 0o022:
            raise GrantError('Unsafe observer token directory.')
        previous = _destination(directory)
        if previous is not None and not replace:
            raise GrantError('Observer grant exists. Replacement requires --replace.')
        pending = []
        with _silent_sdk():
            from schwab.auth import client_from_login_flow
            # Only collect the SDK envelope in memory. Discard the returned client.
            client_from_login_flow(key, secret, CALLBACK, token_path=None,
                                   token_write_func=pending.append, interactive=False)
        if len(pending) != 1:
            raise GrantError('Expected one observer grant.')
        _install(directory, previous, pending[0])
    finally:
        os.close(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--authorize', action='store_true', required=True,
                        help='Confirm exact portal callback match and open the observer login')
    parser.add_argument('--replace', action='store_true', help='Replace an existing observer grant')
    args = parser.parse_args()
    try:
        setup(args.replace)
    except GrantError as exc:
        raise SystemExit(str(exc)) from None
    except (Exception, KeyboardInterrupt, SystemExit):
        raise SystemExit('Observer setup failed or cancelled.') from None
    print('Observer grant saved locally.')


if __name__ == '__main__':
    main()
