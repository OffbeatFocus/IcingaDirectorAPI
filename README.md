# IcingaDirectorAPI

A small Python client for the [Icinga Director REST API](https://icinga.com/docs/icinga-director/latest/doc/70-REST-API/), written in Python.

Targets **Director 1.12** (tested against 1.12.1 with Icinga 2 2.16.7 and Icinga Web 2 2.14.1). Director 1.10 is no longer supported — see [Migration from 1.x](#migration-from-1x).

## Features

- simple authentication
- create, get, list, modify and delete Director objects through object type, name and definition (JSON/dict)
- reports whether a write actually changed anything (`WriteResult`)
- triggers a deployment and reports the running configuration
- configurable TLS verification and timeout

## Installation

```sh
pip install IcingaDirectorAPI
```

## Usage

```python
from IcingaDirectorAPI.director import Director

director = Director('https://icinga-master.example.com', 'username', 'password')
```

### Constructor

| Parameter  | Type            | Default | Description                                                          |
|------------|-----------------|---------|----------------------------------------------------------------------|
| `url`      | string          | —       | **Required.** Base URL of Icinga Web.                                |
| `username` | string          | —       | **Required.** User for basic authentication.                         |
| `password` | string          | —       | **Required.** Password for basic authentication.                     |
| `verify`   | bool or string  | `True`  | `True` uses the system CA store, a path uses that CA bundle, `False` disables verification. |
| `timeout`  | number or None  | `None`  | Seconds per request. `None` waits indefinitely.                      |

Only basic authentication is supported.

```python
# self-signed certificate in a test environment
director = Director('https://icinga-lab:8443', 'user', 'pass', verify='/etc/ssl/lab-ca.crt')

# legacy behaviour, do not use in production
director = Director('https://icinga-lab:8443', 'user', 'pass', verify=False)
```

## Object methods

### Supported object types

```
Command                  CommandTemplate
Dependency               Endpoint
Host                     HostGroup
HostTemplate             Notification
NotificationTemplate     ScheduledDowntime
ScheduledDowntimeApplyRule
Service                  ServiceApplyRule
ServiceGroup             ServiceTemplate
Timeperiod               TimeperiodTemplate
User                     UserGroup
UserTemplate             Zone
```

Every type listed here passes the full matrix: `list`, `get`, `create`, `modify`, no-op (`304`) and `delete`.

Two types the Director knows are **deliberately absent**, because they cannot be represented cleanly:

- `ApiUser` — mechanically clean, but `list` and `get` return the password in clear text.
- `ServiceSet` — no list endpoint, `get` answers `500 {"error":"Not yet"}`, and its composite key does not fit the `name=` selector.

### list()

| Parameter    | Type   | Description                           |
|--------------|--------|---------------------------------------|
| object\_type | string | **Required.** The object type to get. |
| query        | string | Optional. Filters by name.            |

```python
director.objects.list('Host')
director.objects.list('Host', query='webserver')
```

### get()

| Parameter    | Type   | Description                           |
|--------------|--------|---------------------------------------|
| object\_type | string | **Required.** The object type to get. |
| name         | string | **Required.** The object's name.      |

```python
director.objects.get('Host', 'webserver01.domain')
director.objects.get('Service', 'webserver01.domain!ping4')
director.objects.get('NotificationTemplate', 'mail_notifs')
```

### create()

| Parameter    | Type       | Description                                  |
|--------------|------------|----------------------------------------------|
| object\_type | string     | **Required.** The object's type.             |
| name         | string     | **Required.** The object's name.             |
| templates    | list       | **Optional.** Templates to import.           |
| attrs        | dictionary | **Optional.** The object's attributes.       |

```python
director.objects.create(
    'Host',
    'localhost',
    ['generic-host'],
    {'address': '127.0.0.1'})

director.objects.create(
    'Service',
    'localhost!Ping',
    ['generic-service'],
    {'check_command': 'ping4'})

director.objects.create(
    'NotificationTemplate',
    'nt_host-to-jira',
    attrs={'command': 'c_notify', 'notification_interval': '0',
           'period': 't_24x7', 'states': ['Down', 'Up'],
           'types': ['Custom', 'Problem', 'Recovery'], 'users': ['u_jira']})
```

Use the `attrs=` keyword when skipping `templates`. Referenced objects must exist beforehand, the Director looks them up.

### modify()

| Parameter    | Type       | Description                            |
|--------------|------------|----------------------------------------|
| object\_type | string     | **Required.** The object's type.       |
| name         | string     | **Required.** The object's name.       |
| attrs        | dictionary | **Required.** The attributes to change. |

```python
director.objects.modify('Host', 'localhost', {'address': '127.0.1.1'})
director.objects.modify('Service', 'localhost!dummy', {'check_interval': '10m'})
```

### delete()

| Parameter    | Type   | Description                      |
|--------------|--------|----------------------------------|
| object\_type | string | **Required.** The object's type. |
| name         | string | **Required.** The object's name. |

```python
director.objects.delete('Host', 'localhost')
director.objects.delete('ServiceTemplate', 'generic-service')
```

**Important**: an object that is still referenced by another object cannot be deleted. Remove it from the referencing definitions first.

## Change detection

`create`, `modify` and `delete` return a `WriteResult`:

| Field     | Type            | Description                                                        |
|-----------|-----------------|--------------------------------------------------------------------|
| `changed` | bool            | `False` when the Director answered `304 Not Modified`, i.e. the request was a no-op. |
| `object`  | dict or `None`  | The object as the Director returned it, `None` when nothing changed. |

```python
result = director.objects.modify('Host', 'localhost', {'address': '127.0.1.1'})
if result.changed:
    print('changed, new object:', result.object)
else:
    print('already up to date')
```

This matters for idempotent automation: the Director answers `201` for created, `200` for modified, and `304` for "nothing to do" — with an empty body. The last case used to raise a `JSONDecodeError`.

## Deploying

Changes live in the Director until they are deployed. Icinga 2 does not see them before that.

```python
director.objects.deploy()            # {'checksum': '...'}
director.objects.deployment_status() # {'active_configuration': {...}}
```

The checksum returned by `deploy()` is the one `deployment_status()` reports as active afterwards.

A deployment already running is rejected with status `500` and `"already an ongoing package update in progress"`, during the reload with `"Icinga is reloading"`. This raises `IcingaDirectorApiRequestException`; retry after a moment.

## Custom variables

Setting `vars` through the object endpoint works as usual:

```python
director.objects.modify('Host', 'localhost', {'vars': {'os': 'Linux'}})
```

Director 1.12 also offers a dedicated endpoint, which the library does not wrap yet. It only accepts values for variables configured under *Custom Variables* and attached to the object first; `POST /director/host` with `vars` does not have that restriction. Definitions themselves cannot be created through the REST API at all.

## Migration from 1.x

1. **`verify` defaults to `True`.** Calls against a lab with a self-signed certificate need `verify=False` or the CA path, otherwise they raise `SSLError`.
2. **`modify` returns a `WriteResult`**, not the object. `result.object` is the object; `result.changed` tells whether anything happened. Code that used the return value directly must be adapted.
3. **`delete` returns a `WriteResult`** as well.
4. **Director 1.10 is no longer supported.** The `304` handling requires 1.12.

## Testing

The tests run against a live Director, not a mock. `lab/README.md` explains how to bring one up.

```sh
export ICINGA_URL=http://127.0.0.1:8088 ICINGA_DIRECTOR_PATH=director

python3 tests/run_against_lab.py        # all object types, create/modify/delete
python3 tests/check_change_detection.py # WriteResult semantics
python3 tests/check_tls.py              # verify and timeout, needs the TLS terminator
```

## License

GPLv3, see `LICENSE`.
