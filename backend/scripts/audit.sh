#!/bin/sh
# Audit the locked Python dependencies for known vulnerabilities.
#
# --strict makes any package that cannot be audited a failure, so nothing is
# skipped silently. Two documented adjustments:
#   * PyTorch CPU wheels carry a local version tag ("2.15.0+cpu") and are not
#     on PyPI: the tag is stripped so they are audited as the upstream release.
#   * en-core-web-sm (spaCy model weights) is installed from a pinned GitHub
#     release URL, which no vulnerability database indexes: it is excluded.
set -eu

uv export --frozen --no-hashes --format requirements-txt \
  | grep -v '^en-core-web-sm @ ' \
  | sed -E 's/^([A-Za-z0-9_.-]+==[^+ ;]+)\+[A-Za-z0-9.]+/\1/' \
  > /tmp/requirements-audit.txt

uv run --frozen pip-audit -r /tmp/requirements-audit.txt --disable-pip --no-deps --strict
