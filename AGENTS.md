# AGENTS.md

Guidance for agents working on this repository.

## What this is

A small Python client for the [Icinga Director REST API](https://icinga.com/docs/icinga-director/latest/doc/70-REST-API/).
One package, four modules, no third-party dependencies beyond `requests`.

| Path | Purpose |
|---|---|
| `IcingaDirectorAPI/director.py` | `Director` — entry point, holds credentials and the `objects` client |
| `IcingaDirectorAPI/base.py` | `Base` — session, request, `WriteResult`, `_safe_json` |
| `IcingaDirectorAPI/objects.py` | `Objects` — list/get/create/modify/delete/deploy, route table |
| `IcingaDirectorAPI/exceptions.py` | `IcingaDirectorApiException`, `IcingaDirectorApiRequestException` |
| `tests/` | scripts against a live Director, not a test framework |
| `lab/` | how to bring up a throwaway Director (see `lab/README.md`) |
| `PLAN.md` | current work, findings, open decisions |
| `TODO.md` | long-standing ideas, not scheduled |

## Rules that matter

**Only ship what works completely.** Half-working functionality is worse than absent
functionality, because its presence implies it works. Every object type must pass the
full matrix in `tests/feasibility.py` before it enters `allowed_types`. If `list`, `get`,
`create`, `modify`, no-op (`304`), and `delete` are not all clean, the type stays out and
the reason is recorded in `PLAN.md`.

Two types are deliberately absent, do not "fix" that without evidence:

- `ApiUser` — mechanically clean, but `list`/`get` return the password in clear text.
- `ServiceSet` — no list endpoint, `get` answers `500 {"error":"Not yet"}`, composite key.

**Verify against the API, not against plausibility.** `PLAN.md` contains measurements,
including wrong turns that were corrected. The Director's behaviour differs between
object types and between versions; the documentation lags. Use the lab.

**`WriteResult` is the write contract.** The Director answers `201` for created, `200` for
modified, and `304` for "nothing changed" with an empty body. `Base._request` returns
`None` on `304` before the error check; `Base._write` wraps that into
`WriteResult(changed, object)`. Do not turn `304` back into an error.

## Conventions

- Python 3.6 compatible (f-strings and `NamedTuple` are fine, `X | Y` type syntax is not).
- Everything must stay at pylint 10.00. The CI runs `pylint` over every `.py` file it finds,
  which includes `tests/`. `scratch/` is git-ignored and never linted.
  Locally use `./lint.sh` — same scope, exits non-zero on a violation.
  Scripts that need `sys.path` setup disable `wrong-import-position,import-error` inline.
- English in code, docstrings, comments and docs.
- Routes: derived from the type name by default. Types that do not follow the naming
  convention go into `Objects._routes` — do not add `if object_type == ...` branches.
- Services are addressed as `host!service`; `_get_selector` splits them for the query.
- Filtering uses `q=<text>`, not `name=<text>`.

## Testing

The tests need a running Director. Bring one up per `lab/README.md`, then:

```sh
export ICINGA_URL=http://127.0.0.1:8088 ICINGA_DIRECTOR_PATH=director

python3 tests/run_against_lab.py       # all object types, create/modify/delete
python3 tests/check_change_detection.py # 14 assertions on WriteResult.changed
python3 tests/feasibility.py           # matrix for candidate types
```

When adding a type: register it in `tests/test_objects.py`, add a `modify` line in
`tests/test.py` (create/delete iterate the dict, `modify` is explicit), run all three,
and extend `tests/feasibility.py`.

`tests/feasibility.py` creates and deletes objects. Run it against the lab only.

## Pitfalls

- The API is under `/director`, not `/icingaweb2/director`. `lab/README.md` explains the lab.
- Without `Accept: application/json` the API answers with HTML.
- `POST /director/config/deploy` returns `500 "already an ongoing package update in
  progress"` or `"Icinga is reloading"` when a deployment is running. Expected, not a bug.
- Custom variables via `/director/<type>/variables` need the variable to be configured
  under "Custom Variables" and attached to the object first; `POST /director/<type>` with
  `vars` does not. Same for `PUT`; templates can attach on the fly.
- `verify=False` and no timeout are still hardcoded (see `PLAN.md` 3.7).

## Before committing

Run `./lint.sh` — it lints `IcingaDirectorAPI/` and `tests/` in a container and exits
non-zero below 10.00. Then run the test suite above. Do not commit a red suite.
Commit messages are one line.

## Maintaining this file

Update it when the testing setup, the conventions, or the rules above change. Keep it
short. If something is better read in the API docs or `lab/README.md`, link it instead
of restating it.
