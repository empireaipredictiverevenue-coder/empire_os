#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
bin=${PG_BINDIR:-$(pg_config --bindir)}
tmp=$(mktemp -d "${TMPDIR:-/tmp}/native-pg.XXXXXXXX")
cleanup() { "$bin/pg_ctl" -D "$tmp/data" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$tmp"; }
trap cleanup EXIT
"$bin/initdb" -D "$tmp/data" -A trust -U calnode_test --no-instructions >/dev/null
if ! "$bin/pg_ctl" -D "$tmp/data" -l "$tmp/log" -o "-h '' -k $tmp -p 55439" -w start >/dev/null; then cat "$tmp/log" >&2; exit 1; fi
export CALNODE_TEST_DSN="host=$tmp port=55439 dbname=postgres user=calnode_test"
psql "$CALNODE_TEST_DSN" -X -v ON_ERROR_STOP=1 -f "$root/tests/fixtures/native_appointment_identity.sql" -f "$root/proposed/native_appointment_contract_held.sql" >/dev/null
psql "$CALNODE_TEST_DSN" -X -v ON_ERROR_STOP=1 <<'SQL' >/dev/null
CREATE ROLE calnode_fixture_owner LOGIN;
GRANT INSERT, UPDATE, SELECT ON public.owner_appointment_authorizations TO calnode_fixture_owner;
GRANT EXECUTE ON FUNCTION public.native_appointment(uuid,text,text,uuid,uuid,text,text,timestamptz,timestamptz,text) TO calnode_tenant_a, calnode_tenant_b;
SQL
cd "$root"
python3 -m unittest discover -s tests -p 'test_native_appointment_*_candidate.py' -v
python3 -m unittest discover -s tests -p 'test_native_scheduling_candidate.py' -v
