"""
Full round-trip over all object types the library supports.

Runs create_test / modify_test / delete_test from tests/test.py against a lab
instance and reports any failure. Test data comes from tests/test_objects.py.

    ICINGA_URL=http://127.0.0.1:8088 python3 tests/run_against_lab.py
"""

import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from IcingaDirectorAPI.director import Director  # nosec  # pylint: disable=wrong-import-position,import-error
from IcingaDirectorAPI.objects import Objects  # pylint: disable=wrong-import-position,import-error

Objects.base_url_path = os.environ.get("ICINGA_DIRECTOR_PATH", "director")

URL = os.environ.get("ICINGA_URL", "http://127.0.0.1:8088")
USER = os.environ.get("ICINGA_USER", "icingaadmin")
PASSWORD = os.environ.get("ICINGA_PASSWORD", "icinga")

# tests/test.py instantiates its own director at import time
import test as test_module  # pylint: disable=wrong-import-position,wrong-import-order

test_module.director = Director(URL, USER, PASSWORD)
test_module.director.objects.base_url_path = Objects.base_url_path

ERRORS = []
_modify = test_module.director.objects.modify


def recording_modify(object_type, name, attrs):
    """record reported change state per object"""
    result = _modify(object_type, name, attrs)
    CHANGE_LOG.append((object_type, name, result.changed))
    return result


CHANGE_LOG = []
test_module.director.objects.modify = recording_modify


def run(phase, func):
    """run one test phase and collect a failure"""
    print(f"\n{'=' * 70}\n{phase}\n{'=' * 70}")
    try:
        func()
        print(f"[{phase}] finished without exception")
    except Exception as exc:  # pylint: disable=broad-exception-caught
        ERRORS.append((phase, exc))
        print(f"[{phase}] FAILED: {type(exc).__name__}: {exc}")
        traceback.print_exc()


def main():
    """run all phases and return an exit code"""
    print(f"target: {URL}{Objects.base_url_path}")
    run("create", test_module.create_test)
    run("modify", test_module.modify_test)
    run("delete", test_module.delete_test)

    print(f"\n{'=' * 70}\nchange detection during modify")
    print(f"{'=' * 70}")
    for object_type, name, changed in CHANGE_LOG:
        print(f"  {object_type:<22} {name:<22} changed={changed}")

    print()
    if ERRORS:
        print(f"{len(ERRORS)} phase(s) failed: {[p for p, _ in ERRORS]}")
        return 1
    print("all phases passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
