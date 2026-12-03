#!/usr/bin/env bash
set -euo pipefail
# Local temporary PostgreSQL cluster only. No TCP, credentials or existing DB.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OWNER="$ROOT"
BIN="${PG_BIN:-/usr/lib/postgresql/18/bin}"
TMP="$(mktemp -d /tmp/dub-ledger-fixture.XXXXXXXX)"
cleanup() { "$BIN/pg_ctl" -D "$TMP/data" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$TMP"; }
trap cleanup EXIT
"$BIN/initdb" -D "$TMP/data" -A trust -U fixture >/dev/null
if ! "$BIN/pg_ctl" -D "$TMP/data" -o "-c listen_addresses='' -c unix_socket_directories=$TMP" -l "$TMP/log" start >/dev/null; then
  cat "$TMP/log" >&2
  exit 1
fi
export DUB_FIXTURE_DSN="host=$TMP dbname=empire_analytics_fixture user=fixture"
"$BIN/createdb" -h "$TMP" -U fixture empire_analytics_fixture
"$BIN/psql" "$DUB_FIXTURE_DSN" -v ON_ERROR_STOP=1 -c 'CREATE ROLE empiredb_migrator NOLOGIN NOSUPERUSER NOBYPASSRLS; GRANT CREATE ON SCHEMA public TO empiredb_migrator;' >/dev/null
# 018 is loaded verbatim; minimal unrelated tables satisfy its existing reader policies.
"$BIN/psql" "$DUB_FIXTURE_DSN" -v ON_ERROR_STOP=1 <<'SQL' >/dev/null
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
"$BIN/psql" "$DUB_FIXTURE_DSN" -v ON_ERROR_STOP=1 -f "$OWNER/migrations/empiredb/018_tenant_context_foundation.sql" >/dev/null
"$BIN/psql" "$DUB_FIXTURE_DSN" -v ON_ERROR_STOP=1 -f "$OWNER/migrations/empiredb/054_first_party_analytics_ledger_held.sql" >/dev/null
"$BIN/psql" "$DUB_FIXTURE_DSN" -v ON_ERROR_STOP=1 -f "$OWNER/migrations/empiredb/055_first_party_analytics_erasure_held.sql" >/dev/null
"$BIN/psql" "$DUB_FIXTURE_DSN" -v ON_ERROR_STOP=1 -f "$OWNER/migrations/empiredb/075_first_party_analytics_source_taxonomy_v2_held.sql" >/dev/null
"$BIN/psql" "$DUB_FIXTURE_DSN" -v ON_ERROR_STOP=1 -f "$ROOT/sql/native_campaign_receipt_draft.sql" >/dev/null
"$BIN/psql" "$DUB_FIXTURE_DSN" -v ON_ERROR_STOP=1 -c 'REVOKE CREATE ON SCHEMA public FROM empire_analytics_native_writer; GRANT EXECUTE ON FUNCTION public.empire_analytics_native_accept(uuid,text,text,timestamptz,text,text,text,text,text) TO native_fixture_login;' >/dev/null
cd "$ROOT"
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$ROOT:$OWNER" python3 -m unittest discover -s tests/analytics -p 'test_native_restricted_postgres.py' -v
