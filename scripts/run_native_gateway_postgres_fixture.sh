#!/usr/bin/env bash
set -euo pipefail
# Local temporary PostgreSQL cluster only. No TCP, credentials or existing DB.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OWNER="$ROOT"
# Refuse modified migrations or native SQL: the fixture exercises owner HEAD bytes.
for source in migrations/empiredb/018_tenant_context_foundation.sql migrations/empiredb/054_first_party_analytics_ledger_held.sql migrations/empiredb/055_first_party_analytics_erasure_held.sql migrations/empiredb/075_first_party_analytics_source_taxonomy_v2_held.sql sql/native_campaign_receipt_draft.sql; do
  git -C "$ROOT" show "eb9d02a2d2f6f89eeab9fbe8fcffdde72d573b02:$source" | cmp -s - "$ROOT/$source" || { printf 'Fixture source differs from owner commit: %s\n' "$source" >&2; exit 1; }
done
BIN="/usr/lib/postgresql/18/bin"
# Do not inherit any libpq defaults, service files, passwords, or options.
while IFS= read -r name; do unset "$name"; done < <(compgen -A variable PG)
PORT=55439
TMP="$(mktemp -d /tmp/native-gateway-fixture.XXXXXXXX)"
cleanup() { "$BIN/pg_ctl" -D "$TMP/data" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$TMP"; }
trap cleanup EXIT
"$BIN/initdb" -D "$TMP/data" -A trust -U fixture --encoding=UTF8 --locale=C >/dev/null
if ! "$BIN/pg_ctl" -D "$TMP/data" -o "-c listen_addresses='' -c unix_socket_directories=$TMP -c port=$PORT" -l "$TMP/log" start >/dev/null; then
  cat "$TMP/log" >&2
  exit 1
fi
export NATIVE_GATEWAY_FIXTURE_SOCKET="$TMP" NATIVE_GATEWAY_FIXTURE_PORT="$PORT"
"$BIN/createdb" -h "$TMP" -p "$PORT" -U fixture --maintenance-db=postgres empire_analytics_fixture
"$BIN/psql" -h "$TMP" -p "$PORT" -U fixture -d empire_analytics_fixture -v ON_ERROR_STOP=1 -c 'CREATE ROLE empiredb_migrator NOLOGIN NOSUPERUSER NOBYPASSRLS; GRANT CREATE ON SCHEMA public TO empiredb_migrator;' >/dev/null
# 018 is loaded verbatim; minimal unrelated tables satisfy its existing reader policies.
"$BIN/psql" -h "$TMP" -p "$PORT" -U fixture -d empire_analytics_fixture -v ON_ERROR_STOP=1 <<'SQL' >/dev/null
CREATE ROLE empiredb_app NOLOGIN; CREATE ROLE empiredb_readonly NOLOGIN;
CREATE ROLE empiredb_tenant_reader NOLOGIN;
CREATE ROLE native_fixture_login LOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS;
CREATE ROLE empire_analytics_native_writer NOLOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS;
GRANT USAGE, CREATE ON SCHEMA public TO empire_analytics_native_writer;
SET ROLE empiredb_migrator;
CREATE TABLE public.buyers(id uuid, org_id uuid);
CREATE TABLE public.buyer_subscriptions(buyer_id uuid);
CREATE TABLE public.fulfilment_orders(buyer_id uuid);
CREATE TABLE public.commercial_events(buyer_id uuid);
CREATE TABLE public.commercial_evidence_registry(buyer_id uuid);
RESET ROLE;
SQL
"$BIN/psql" -h "$TMP" -p "$PORT" -U fixture -d empire_analytics_fixture -v ON_ERROR_STOP=1 -f "$OWNER/migrations/empiredb/018_tenant_context_foundation.sql" >/dev/null
"$BIN/psql" -h "$TMP" -p "$PORT" -U fixture -d empire_analytics_fixture -v ON_ERROR_STOP=1 -f "$OWNER/migrations/empiredb/054_first_party_analytics_ledger_held.sql" >/dev/null
"$BIN/psql" -h "$TMP" -p "$PORT" -U fixture -d empire_analytics_fixture -v ON_ERROR_STOP=1 -f "$OWNER/migrations/empiredb/055_first_party_analytics_erasure_held.sql" >/dev/null
"$BIN/psql" -h "$TMP" -p "$PORT" -U fixture -d empire_analytics_fixture -v ON_ERROR_STOP=1 -f "$OWNER/migrations/empiredb/075_first_party_analytics_source_taxonomy_v2_held.sql" >/dev/null
"$BIN/psql" -h "$TMP" -p "$PORT" -U fixture -d empire_analytics_fixture -v ON_ERROR_STOP=1 -f "$ROOT/sql/native_campaign_receipt_draft.sql" >/dev/null
"$BIN/psql" -h "$TMP" -p "$PORT" -U fixture -d empire_analytics_fixture -v ON_ERROR_STOP=1 -c 'REVOKE CREATE ON SCHEMA public FROM empire_analytics_native_writer; GRANT EXECUTE ON FUNCTION public.empire_analytics_native_accept(uuid,text,text,timestamptz,text,text,text,text,text) TO native_fixture_login;' >/dev/null
cd "$ROOT"
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$ROOT" /srv/empire_os/.venv/bin/python -m pytest -q tests/analytics/test_native_gateway_postgres.py
