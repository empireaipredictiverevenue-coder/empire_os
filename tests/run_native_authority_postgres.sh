#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
owner=${NATIVE_OWNER_TREE:-/home/ubuntu/empire_worktrees/smart_crm_authenticated_workspace_20261022}
source_pin=46dc07b7c8a1fa2cec16ad68679c1a53222f60c7
git -C "$owner" cat-file -e "$source_pin^{commit}"
bin=/usr/lib/postgresql/18/bin
for executable in initdb pg_ctl createdb psql; do test -x "$bin/$executable" || { echo "missing PostgreSQL 18 binary: $bin/$executable" >&2; exit 1; }; done
# Do not inherit any libpq environment, including credentials or service configuration.
while IFS='=' read -r name _; do
  case "$name" in PG*) unset "$name" ;; esac
done < <(env)
export PGSERVICEFILE=/dev/null PGPASSFILE=/dev/null
tmp=$(mktemp -d /tmp/native-authority-pg.XXXXXXXX)
started=0
cleanup() {
  if (( started )) || [[ -f "$tmp/data/postmaster.pid" ]]; then "$bin/pg_ctl" -D "$tmp/data" -m immediate -w stop >/dev/null 2>&1 || { echo "failed to stop disposable cluster; preserving $tmp" >&2; return 1; }; fi
  rm -rf -- "$tmp"
}
trap cleanup EXIT
"$bin/initdb" -D "$tmp/data" -A trust -U native_admin --no-instructions >/dev/null
"$bin/pg_ctl" -D "$tmp/data" -l "$tmp/log" -o "-h '' -k $tmp -p 55439" -w start >/dev/null
started=1
"$bin/createdb" -h "$tmp" -p 55439 -U native_admin --maintenance-db=postgres crm_membership_fixture
export NATIVE_TEST_DSN="host=$tmp port=55439 dbname=crm_membership_fixture"
export NATIVE_TEST_SOCKET="$tmp"
contract="$root/proposed/appointment_contract.sql"
if [[ ! -f "$contract" ]]; then contract="$root/proposed/native_appointment_contract_held.sql"; fi
test -f "$contract" || { echo 'apply the existing native appointment owner patch first' >&2; exit 1; }
git -C "$owner" show "$source_pin:migrations/empiredb/018_tenant_context_foundation.sql" > "$tmp/018.sql"
git -C "$owner" show "$source_pin:migrations/empiredb/041_crm_membership_authority.sql" > "$tmp/041.sql"
"$bin/psql" -h "$tmp" -p 55439 -U native_admin -d crm_membership_fixture -X -v ON_ERROR_STOP=1 -f "$root/tests/fixtures/native_authority_setup.sql" -f "$tmp/018.sql" -f "$tmp/041.sql" -f "$contract" -f "$root/proposed/native_authority_held.sql" -f "$root/tests/fixtures/native_authority_grants.sql" -f "$root/proposed/native_appointment_wrapper_held.sql" -f "$root/tests/fixtures/native_wrapper_grants.sql" >/dev/null
cd "$root"
python3 -m unittest discover -s tests -p 'test_native_authority_postgres.py' -v

python3 -m unittest discover -s tests -p 'test_native_wrapper_postgres.py' -v
