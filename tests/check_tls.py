"""
TLS and timeout check against the lab terminator.

Runs the same request three ways and asserts that verification actually does
something: it must succeed with the right CA and must fail with a wrong one.
A test that only proves "https works" proves nothing.

    ICINGA_TLS_URL=https://localhost:8443 ICINGA_CA=../scratch/tls/ca.crt \
      python3 tests/check_tls.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests  # pylint: disable=wrong-import-position,import-error

from IcingaDirectorAPI.director import Director  # nosec  # pylint: disable=wrong-import-position,import-error
from IcingaDirectorAPI.objects import Objects  # pylint: disable=wrong-import-position,import-error

URL = os.environ.get("ICINGA_TLS_URL", "https://localhost:8443")
CA = os.environ.get("ICINGA_CA", "scratch/tls/ca.crt")
USER = os.environ.get("ICINGA_USER", "icingaadmin")
PASSWORD = os.environ.get("ICINGA_PASSWORD", "icinga")

# the lab serves the Director below /director, not /icingaweb2/director
Objects.base_url_path = os.environ.get("ICINGA_DIRECTOR_PATH", "director")

FAILURES = []


def check(label, got, expected):
    """compare and record one assertion"""
    ok = got == expected
    print(f'{"PASS" if ok else "FAIL"}  {label:<52} got={got!r} want={expected!r}')
    if not ok:
        FAILURES.append(label)


def main():
    """run the checks against the lab and return an exit code"""
    print(f"target: {URL}")
    print(f"ca    : {CA}\n")

    # 1. correct CA: must reach the API
    director = Director(URL, USER, PASSWORD, verify=CA)
    hosts = director.objects.list("Host")
    check("verify=<right CA>: request succeeds", isinstance(hosts, list), True)
    check("verify=<right CA>: returns hosts", len(hosts) > 0, True)

    # 2. wrong CA: the system store does not know the lab CA, so it must raise
    director = Director(URL, USER, PASSWORD, verify=True)
    try:
        director.objects.list("Host")
        check("verify=True: rejects unknown CA", "no error", "SSLError")
    except requests.exceptions.SSLError:
        check("verify=True: rejects unknown CA", "SSLError", "SSLError")

    # 3. verification off: works, and that is the documented opt-out
    director = Director(URL, USER, PASSWORD, verify=False)
    check("verify=False: request succeeds", isinstance(director.objects.list("Host"), list), True)

    # 4. timeout is passed through. A tiny timeout against a real request must fire.
    director = Director(URL, USER, PASSWORD, verify=CA, timeout=0.001)
    try:
        director.objects.list("Host")
        check("timeout: aborts the request", "no error", "Timeout")
    except requests.exceptions.ReadTimeout:
        check("timeout: aborts the request", "Timeout", "Timeout")
    except requests.exceptions.ConnectionError:
        # a 1 ms timeout can also surface as a connect timeout
        check("timeout: aborts the request", "Timeout", "Timeout")

    print()
    if FAILURES:
        print(f"{len(FAILURES)} FAILED: {FAILURES}")
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
