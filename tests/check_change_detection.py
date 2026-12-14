"""
Change-detection check against a running Icinga Director 1.12.1.

Verifies that create/modify/delete report truthfully whether the object changed.
Needs a lab instance; set ICINGA_URL / ICINGA_USER / ICINGA_PASSWORD.

    python3 check_change_detection.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from IcingaDirectorAPI.director import Director  # nosec  # pylint: disable=wrong-import-position,import-error
from IcingaDirectorAPI.objects import Objects  # pylint: disable=wrong-import-position,import-error
from IcingaDirectorAPI.exceptions import IcingaDirectorApiException  # pylint: disable=wrong-import-position,import-error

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
    director = Director(
        os.environ.get("ICINGA_URL", "http://127.0.0.1:8088"),
        os.environ.get("ICINGA_USER", "icingaadmin"),
        os.environ.get("ICINGA_PASSWORD", "icinga"),
    )
    objects = director.objects
    name = "cd_probe"

    # clean slate
    try:
        objects.delete("Host", name)
    except IcingaDirectorApiException:  # object is not there yet
        pass

    result = objects.create("Host", name, attrs={"address": "10.20.0.1"})
    check("create: reports changed", result.changed, True)
    check("create: returns the object", result.object is not None, True)
    check("create: object_name", result.object["object_name"], name)

    result = objects.modify("Host", name, {"address": "10.20.0.2"})
    check("modify (real change): reports changed", result.changed, True)
    check("modify (real change): returns object", result.object is not None, True)

    result = objects.modify("Host", name, {"address": "10.20.0.2"})
    check("modify (no-op): reports unchanged", result.changed, False)
    check("modify (no-op): returns None", result.object, None)

    result = objects.modify("Host", name, {"address": "10.20.0.1"})
    check("modify (revert): reports changed", result.changed, True)

    # An empty body is rejected by the API (400), so it is not a valid probe.

    # custom variables take a separate code path in the Director
    result = objects.modify("Host", name, {"vars": {"probe": "a"}})
    check("modify vars (new): reports changed", result.changed, True)
    result = objects.modify("Host", name, {"vars": {"probe": "a"}})
    check("modify vars (no-op): reports unchanged", result.changed, False)

    # property unchanged, var changed -> the Director fixes the 304 up to 200
    result = objects.modify("Host", name, {"address": "10.20.0.1", "vars": {"probe": "b"}})
    check("modify prop-same + var-new: reports changed", result.changed, True)

    result = objects.delete("Host", name)
    check("delete: reports changed", result.changed, True)
    check("delete: returns the object", result.object is not None, True)

    # get must stay untouched by the change-detection logic
    got = objects.get("Host", "icinga2")
    check("get: returns an object", isinstance(got, dict), True)

    print()
    if FAILURES:
        print(f"{len(FAILURES)} FAILED: {FAILURES}")
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
