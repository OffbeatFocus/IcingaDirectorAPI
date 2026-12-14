# -*- coding: utf-8 -*-
"""
Feasibility check for candidate object types.

Answers one question per type: can this be represented cleanly by the library's
list/get/create/modify/delete contract, including change detection (201/200/304)
and the name selector? A type that needs special cases, leaks secrets, or only
works halfway is NOT added.

    ICINGA_URL=http://127.0.0.1:8088 python3 tests/feasibility.py
"""

import os
import sys

import requests

URL = os.environ.get("ICINGA_URL", "http://127.0.0.1:8088") + "/director"
AUTH = (
    os.environ.get("ICINGA_USER", "icingaadmin"),
    os.environ.get("ICINGA_PASSWORD", "icinga"),
)

SESSION = requests.Session()
SESSION.auth = AUTH
SESSION.headers = {"Accept": "application/json"}


def call(method, path, payload=None):
    """raw request, returns (status, body)"""
    kwargs = {"verify": False}
    if payload is not None:
        kwargs["json"] = payload
    response = SESSION.request(method, f"{URL}/{path}", **kwargs)
    try:
        body = response.json()
    except ValueError:
        body = response.text
    return response.status_code, body


def show(label, status, body):
    """one matrix row"""
    if isinstance(body, (dict, list)):
        text = str(body)
    else:
        text = str(body)
    print(f"    {label:<34} {status}  {text[:96]}")


RESULTS = {}


def probe(type_name, **cfg):
    """
    run the full matrix for one object type

    cfg keys: singular, plural, object_type, name, payload, attrs, selector
    """
    singular = cfg["singular"]
    plural = cfg["plural"]
    name = cfg["name"]
    selector = cfg.get("selector", f"name={name}")
    outcome = []

    print(f"\n{'=' * 78}\n{type_name}\n{'=' * 78}")

    # 1. list on an empty/clean state
    status, body = call("GET", plural)
    show("list", status, body)
    outcome.append(("list", status))

    # 2. create
    create_payload = {"object_name": name, "object_type": cfg["object_type"]}
    create_payload.update(cfg["payload"])
    status, body = call("POST", singular, create_payload)
    show("create", status, body)
    outcome.append(("create", status))

    if status not in (200, 201):
        RESULTS[type_name] = outcome
        print("    -> create rejected, cannot continue matrix")
        return

    # 3. get by name (the selector the library uses)
    status, body = call("GET", f"{singular}?{selector}")
    show("get by name", status, body)
    outcome.append(("get", status))

    # 4. get with the generic "name=" selector — does the convention hold?
    status, body = call("GET", f"{singular}?name={name}")
    show("get via name= (generic)", status, body)
    outcome.append(("get_name", status))

    # 5. list now contains it, and does the list leak anything
    status, body = call("GET", plural)
    found = None
    if isinstance(body, dict):
        found = [o.get("object_name") for o in body.get("objects", [])]
    show("list after create", status, found)
    outcome.append(("list_after", status))

    # 6. modify with an actual change
    status, body = call("POST", f"{singular}?{selector}", cfg["attrs"])
    show("modify (changed)", status, body)
    outcome.append(("modify", status))

    # 7. modify with the identical payload — must be 304 for change detection
    status, body = call("POST", f"{singular}?{selector}", cfg["attrs"])
    show("modify (no-op)", status, body)
    outcome.append(("modify_noop", status))

    # 8. delete
    status, body = call("DELETE", f"{singular}?{selector}")
    show("delete", status, body)
    outcome.append(("delete", status))

    # 9. get after delete
    status, body = call("GET", f"{singular}?{selector}")
    show("get after delete", status, body)
    outcome.append(("gone", status))

    RESULTS[type_name] = outcome


def main():
    """probe every candidate type and report the verdicts"""

    probe(
        "ScheduledDowntime",
        singular="scheduled-downtime",
        plural="scheduled-downtimes",
        object_type="apply",
        name="fd_probe_sd",
        payload={
            "author": "probe",
            "comment": "probe",
            "fixed": True,
            "duration": 500,
            "with_services": True,
            "apply_to": "host",
            "assign_filter": 'host.name="icinga2"',
            "ranges": {"tuesday": "00:00-24:00"},
        },
        attrs={"duration": 1000},
    )

    probe(
        "ApiUser",
        singular="apiuser",
        plural="apiusers",
        object_type="external_object",
        name="fd_probe_api",
        payload={"password": "probe-secret", "permissions": "*"},
        attrs={"permissions": "host.*"},
    )

    probe(
        "Dependency",
        singular="dependency",
        plural="dependencies",
        object_type="object",
        name="fd_probe_dep",
        payload={
            "parent_host": "icinga2",
            "child_host": "icingaweb",
            "object_type": "object",
        },
        attrs={"child_host": "icingadb-redis"},
    )

    print(f"\n{'=' * 78}\nSUMMARY — expected: list 200, create 201, get 200,\n"
          f"modify 200, modify_noop 304, delete 200, gone 404\n{'=' * 78}")
    for type_name, outcome in RESULTS.items():
        got = dict(outcome)
        verdict = []
        expected = {
            "list": 200, "create": 201, "get": 200, "get_name": 200,
            "list_after": 200, "modify": 200, "modify_noop": 304,
            "delete": 200, "gone": 404,
        }
        for key, want in expected.items():
            have = got.get(key)
            verdict.append("ok" if have == want else f"{key}={have}!= {want}")
        bad = [v for v in verdict if v != "ok"]
        print(f"  {type_name:<20} {'CLEAN' if not bad else 'PROBLEMS: ' + ', '.join(bad)}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
