"""Separately authorized, single observer preferences GET. Never start a session."""
import argparse
import json

import httpx

from . import grants


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--check-preferences', action='store_true', required=True)
    parser.parse_args()
    status = None
    with grants.quiet_logs():
        try:
            headers = {'Authorization': 'Bearer ' + grants.observer()}
            # Exit after headers, even on success. No body decoding or SDK login.
            with httpx.stream('GET', grants.PREFERENCES, headers=headers, timeout=15,
                              follow_redirects=False, trust_env=False) as response:
                code = response.status_code
                if type(code) is int and 100 <= code <= 599:
                    status = code
        except (Exception, KeyboardInterrupt):
            pass
    print(json.dumps(dict(startup_stage='preferences', http_status=status)))
    if status != 200:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
