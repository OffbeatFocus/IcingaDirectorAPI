#!/usr/bin/env sh
#
# Lint the package and the tests — the same scope the GitHub workflow checks.
#
# pylint is not installed on the host, so this runs it in a throwaway container.
# Exits non-zero as soon as one file scores below 10.00.
#
#   ./lint.sh
#
set -eu

cd "$(dirname "$0")"

if command -v podman >/dev/null 2>&1; then
    RUNTIME=podman
elif command -v docker >/dev/null 2>&1; then
    RUNTIME=docker
else
    echo "neither podman nor docker found in PATH" >&2
    exit 1
fi

# The image is a moving tag. Pin it here if a run ever behaves differently
# than expected, do not pin by default — the point is to catch new warnings.
"$RUNTIME" run --rm -v "$PWD":/src:z -w /src docker.io/library/python:3.12-slim sh -c '
pip install --quiet --disable-pip-version-check pylint requests || exit 1

status=0
for file in IcingaDirectorAPI/*.py tests/*.py; do
    printf "%-34s" "$file"
    if output=$(pylint "$file" 2>&1); then
        score=$(echo "$output" | grep -oE "rated at [0-9.]+" | cut -d" " -f3)
        echo "$score"
    else
        echo "BELOW 10.00"
        echo "$output" | sed "s/^/    /"
        status=1
    fi
done

exit $status
'
