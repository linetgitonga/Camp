#!/usr/bin/env bash
set -euo pipefail
# Safe migration flow: pre-validate with --check, then migrate. Backup DB first in prod.
python manage.py migrate --check
python manage.py migrate
