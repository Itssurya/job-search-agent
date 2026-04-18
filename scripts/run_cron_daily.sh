#!/usr/bin/env bash
# Daily cron entry: search jobs, email new listings (no LLM).
# Crontab example (9:00 daily):
#   0 9 * * * /home/you/Documents/project/job-search-agent/scripts/run_cron_daily.sh >> /home/you/Documents/project/job-search-agent/cron.log 2>&1
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

# Cron jobs often have a minimal environment; Playwright and SSL need a sane HOME/PATH.
export HOME="${HOME:-}"
if [[ -z "${HOME}" ]] && command -v getent >/dev/null 2>&1; then
  export HOME="$(getent passwd "$(id -un)" | cut -d: -f6)"
fi
export PATH="/usr/local/bin:/usr/bin:/bin:${PATH:-}"

PY="${ROOT}/.venv/bin/python"
if [[ ! -x "${PY}" ]]; then
  echo "run_cron_daily.sh: missing venv python at ${PY}" >&2
  exit 1
fi

exec "${PY}" "${ROOT}/main.py" --cron-daily --email-top "${CRON_EMAIL_TOP:-20}"
