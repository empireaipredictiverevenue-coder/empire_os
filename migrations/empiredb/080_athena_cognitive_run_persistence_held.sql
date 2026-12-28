-- ATHENA persistent cognitive-run and stage-lease foundation.
--
-- IMPORTANT:
--   PREPARED ONLY. HELD. Do not apply without explicit founder approval.
--
-- Purpose:
--   Canonical EmpireDB persistence contract for tenant-scoped cognitive run
--   checkpoints (immutable, digest-chained) and durable stage intents,
--   heartbeats and recovery leases.
--
-- Security:
--   Tables and functions are granted only to the dedicated NOLOGIN runtime
--   role empire_athena_runtime. The generic empiredb_app role receives no
--   access. The database operator must separately grant membership in
--   empire_athena_runtime to the dedicated ATHENA login role before runtime
--   use; this migration does not grant membership to empiredb_app or any
--   commercial/revenue role. No commercial, outbound, payment or revenue
--   authority is added.

BEGIN;
SET LOCAL ROLE empiredb_migrator;

DO $$ BEGIN
  IF current_database() <> 'empiredb' THEN
    RAISE EXCEPTION 'EmpireDB required';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'empire_athena_runtime') THEN
    EXECUTE 'CREATE ROLE empire_athena_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT';
  END IF;
END $$;

CREATE TABLE public.athena_cognitive_runs (
  tenant_id text NOT NULL CHECK (btrim(tenant_id) <> '' AND length(tenant_id) <= 256),
  cognitive_run_id text NOT NULL
    CHECK (cognitive_run_id ~ '^athena-crun:[0-9a-f]{32}$'),
  task_id text NOT NULL CHECK (btrim(task_id) <> '' AND length(task_id) <= 256),
  latest_checkpoint_version integer NOT NULL
    CHECK (latest_checkpoint_version BETWEEN 1 AND 512),
  lifecycle_state text NOT NULL
    CHECK (lifecycle_state IN ('ACTIVE', 'PENDING_APPROVAL', 'COMPLETED', 'RECOVERY_REQUIRED', 'RETIRED')),
  checkpoint_digest text NOT NULL CHECK (checkpoint_digest ~ '^[0-9a-f]{64}$'),
  created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  PRIMARY KEY (tenant_id, cognitive_run_id)
);

CREATE TABLE public.athena_cognitive_run_checkpoints (
  tenant_id text NOT NULL,
  cognitive_run_id text NOT NULL,
  checkpoint_version integer NOT NULL CHECK (checkpoint_version BETWEEN 1 AND 512),
  checkpoint_digest text NOT NULL CHECK (checkpoint_digest ~ '^[0-9a-f]{64}$'),
  previous_checkpoint_digest text
    CHECK (previous_checkpoint_digest IS NULL OR previous_checkpoint_digest ~ '^[0-9a-f]{64}$'),
  submission_digest text NOT NULL CHECK (submission_digest ~ '^[0-9a-f]{64}$'),
  request_idempotency_key text,
  lifecycle_state text NOT NULL
    CHECK (lifecycle_state IN ('ACTIVE', 'PENDING_APPROVAL', 'COMPLETED', 'RECOVERY_REQUIRED', 'RETIRED')),
  recorded_at timestamptz NOT NULL,
  checkpoint jsonb NOT NULL CHECK (
    jsonb_typeof(checkpoint) = 'object'
    AND checkpoint->>'schema_version' = 'athena.cognitive_checkpoint.v1'
    AND checkpoint->>'tenant_id' = tenant_id
    AND checkpoint->>'cognitive_run_id' = cognitive_run_id
    AND (checkpoint->>'checkpoint_version')::integer = checkpoint_version
    AND checkpoint->>'checkpoint_digest' = checkpoint_digest
    AND checkpoint->>'submission_digest' = submission_digest
    AND checkpoint->>'lifecycle_state' = lifecycle_state
  ),
  PRIMARY KEY (tenant_id, cognitive_run_id, checkpoint_version),
  FOREIGN KEY (tenant_id, cognitive_run_id)
    REFERENCES public.athena_cognitive_runs (tenant_id, cognitive_run_id)
    ON DELETE RESTRICT
);

CREATE TABLE public.athena_cognitive_stage_lease_events (
  tenant_id text NOT NULL,
  cognitive_run_id text NOT NULL,
  lease_id text NOT NULL CHECK (lease_id ~ '^athena-lease:[0-9a-f]{32}$'),
  lease_version integer NOT NULL CHECK (lease_version BETWEEN 1 AND 200),
  event_digest text NOT NULL CHECK (event_digest ~ '^[0-9a-f]{64}$'),
  previous_event_digest text
    CHECK (previous_event_digest IS NULL OR previous_event_digest ~ '^[0-9a-f]{64}$'),
  event jsonb NOT NULL CHECK (
    jsonb_typeof(event) = 'object'
    AND event->>'schema_version' = 'athena.cognitive_stage_lease_event.v1'
    AND event->>'tenant_id' = tenant_id
    AND event->>'cognitive_run_id' = cognitive_run_id
    AND event->>'lease_id' = lease_id
    AND (event->>'lease_version')::integer = lease_version
    AND event->>'event_digest' = event_digest
  ),
  PRIMARY KEY (tenant_id, cognitive_run_id, lease_id, lease_version),
  FOREIGN KEY (tenant_id, cognitive_run_id)
    REFERENCES public.athena_cognitive_runs (tenant_id, cognitive_run_id)
    ON DELETE RESTRICT
);

CREATE OR REPLACE FUNCTION public.guard_athena_cognitive_append_only()
RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER SET search_path = ''
AS $$
BEGIN
  RAISE EXCEPTION 'athena cognitive history is append-only';
END;
$$;

CREATE TRIGGER guard_athena_cognitive_checkpoints_append_only
BEFORE UPDATE OR DELETE ON public.athena_cognitive_run_checkpoints
FOR EACH ROW EXECUTE FUNCTION public.guard_athena_cognitive_append_only();

CREATE TRIGGER guard_athena_cognitive_stage_leases_append_only
BEFORE UPDATE OR DELETE ON public.athena_cognitive_stage_lease_events
FOR EACH ROW EXECUTE FUNCTION public.guard_athena_cognitive_append_only();

ALTER TABLE public.athena_cognitive_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.athena_cognitive_run_checkpoints ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.athena_cognitive_stage_lease_events ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.athena_cognitive_runs,
  public.athena_cognitive_run_checkpoints,
  public.athena_cognitive_stage_lease_events FROM PUBLIC;

GRANT SELECT, INSERT, UPDATE ON public.athena_cognitive_runs TO empire_athena_runtime;
GRANT SELECT, INSERT ON public.athena_cognitive_run_checkpoints TO empire_athena_runtime;
GRANT SELECT, INSERT ON public.athena_cognitive_stage_lease_events TO empire_athena_runtime;

CREATE POLICY athena_cognitive_runs_runtime ON public.athena_cognitive_runs
FOR ALL TO empire_athena_runtime USING (true) WITH CHECK (true);
CREATE POLICY athena_cognitive_checkpoints_runtime ON public.athena_cognitive_run_checkpoints
FOR ALL TO empire_athena_runtime USING (true) WITH CHECK (true);
CREATE POLICY athena_cognitive_stage_leases_runtime ON public.athena_cognitive_stage_lease_events
FOR ALL TO empire_athena_runtime USING (true) WITH CHECK (true);

CREATE OR REPLACE FUNCTION public.athena_append_cognitive_checkpoint(
  p_tenant_id text,
  p_cognitive_run_id text,
  p_expected_version integer,
  p_checkpoint jsonb
) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path = '' AS $$
DECLARE
  v_version integer := p_expected_version + 1;
  v_existing public.athena_cognitive_run_checkpoints%ROWTYPE;
  v_run public.athena_cognitive_runs%ROWTYPE;
  v_digest text := p_checkpoint->>'checkpoint_digest';
  v_prev text := p_checkpoint->>'previous_checkpoint_digest';
  v_sub text := p_checkpoint->>'submission_digest';
  v_life text := p_checkpoint->>'lifecycle_state';
BEGIN
  IF p_expected_version IS NULL OR p_expected_version < 0 OR v_version > 512 THEN
    RAISE EXCEPTION 'checkpoint_version_invalid';
  END IF;
  IF p_checkpoint IS NULL OR jsonb_typeof(p_checkpoint) <> 'object' THEN
    RAISE EXCEPTION 'checkpoint_contract_invalid';
  END IF;
  IF p_checkpoint->>'schema_version' IS DISTINCT FROM 'athena.cognitive_checkpoint.v1'
     OR p_checkpoint->>'tenant_id' IS DISTINCT FROM p_tenant_id
     OR p_checkpoint->>'cognitive_run_id' IS DISTINCT FROM p_cognitive_run_id
     OR (p_checkpoint->>'checkpoint_version') IS DISTINCT FROM v_version::text
     OR v_digest IS NULL OR length(v_digest) <> 64
     OR v_sub IS NULL OR length(v_sub) <> 64
     OR v_life IS NULL
     OR v_life NOT IN ('ACTIVE','PENDING_APPROVAL','COMPLETED','RECOVERY_REQUIRED','RETIRED')
     OR btrim(COALESCE(p_checkpoint->>'task_id','')) = '' THEN
    RAISE EXCEPTION 'checkpoint_contract_invalid';
  END IF;
  IF p_expected_version = 0 THEN
    IF v_prev IS NOT NULL THEN
      RAISE EXCEPTION 'checkpoint_chain_start_invalid';
    END IF;
    INSERT INTO public.athena_cognitive_runs (
      tenant_id, cognitive_run_id, task_id, latest_checkpoint_version,
      lifecycle_state, checkpoint_digest, created_at, updated_at
    ) VALUES (
      p_tenant_id, p_cognitive_run_id, p_checkpoint->>'task_id', 1,
      v_life, v_digest,
      COALESCE((p_checkpoint->>'recorded_at')::timestamptz, clock_timestamp()),
      COALESCE((p_checkpoint->>'recorded_at')::timestamptz, clock_timestamp())
    ) ON CONFLICT (tenant_id, cognitive_run_id) DO NOTHING;
    SELECT * INTO v_run FROM public.athena_cognitive_runs
      WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id
      FOR UPDATE;
    IF v_run.latest_checkpoint_version >= 1 THEN
      SELECT * INTO v_existing FROM public.athena_cognitive_run_checkpoints
        WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id
          AND checkpoint_version = 1;
      IF FOUND THEN
        RETURN jsonb_build_object('created', false, 'checkpoint', v_existing.checkpoint);
      END IF;
      RAISE EXCEPTION 'stale_checkpoint_version';
    END IF;
    INSERT INTO public.athena_cognitive_run_checkpoints (
      tenant_id, cognitive_run_id, checkpoint_version, checkpoint_digest,
      previous_checkpoint_digest, submission_digest, request_idempotency_key,
      lifecycle_state, recorded_at, checkpoint
    ) VALUES (
      p_tenant_id, p_cognitive_run_id, 1, v_digest, NULL, v_sub,
      p_checkpoint->>'request_idempotency_key', v_life,
      (p_checkpoint->>'recorded_at')::timestamptz, p_checkpoint
    );
    RETURN jsonb_build_object('created', true, 'checkpoint', p_checkpoint);
  END IF;
  IF v_prev IS NULL OR length(v_prev) <> 64 THEN
    RAISE EXCEPTION 'checkpoint_contract_invalid';
  END IF;
  SELECT * INTO v_run FROM public.athena_cognitive_runs
    WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id
    FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'cognitive_run_not_found';
  END IF;
  SELECT * INTO v_existing FROM public.athena_cognitive_run_checkpoints
    WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id
      AND checkpoint_version = v_version;
  IF FOUND THEN
    RETURN jsonb_build_object('created', false, 'checkpoint', v_existing.checkpoint);
  END IF;
  IF v_run.latest_checkpoint_version <> p_expected_version THEN
    RAISE EXCEPTION 'stale_checkpoint_version';
  END IF;
  IF v_prev IS DISTINCT FROM v_run.checkpoint_digest THEN
    RAISE EXCEPTION 'checkpoint_previous_digest_mismatch';
  END IF;
  IF v_run.task_id IS DISTINCT FROM p_checkpoint->>'task_id' THEN
    RAISE EXCEPTION 'checkpoint_task_mismatch';
  END IF;
  INSERT INTO public.athena_cognitive_run_checkpoints (
    tenant_id, cognitive_run_id, checkpoint_version, checkpoint_digest,
    previous_checkpoint_digest, submission_digest, request_idempotency_key,
    lifecycle_state, recorded_at, checkpoint
  ) VALUES (
    p_tenant_id, p_cognitive_run_id, v_version, v_digest, v_prev, v_sub,
    p_checkpoint->>'request_idempotency_key', v_life,
    (p_checkpoint->>'recorded_at')::timestamptz, p_checkpoint
  );
  UPDATE public.athena_cognitive_runs
     SET latest_checkpoint_version = v_version,
         lifecycle_state = v_life,
         checkpoint_digest = v_digest,
         updated_at = (p_checkpoint->>'recorded_at')::timestamptz
   WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id;
  RETURN jsonb_build_object('created', true, 'checkpoint', p_checkpoint);
END;
$$;

CREATE OR REPLACE FUNCTION public.athena_read_cognitive_checkpoints(
  p_tenant_id text,
  p_cognitive_run_id text
) RETURNS jsonb
LANGUAGE sql STABLE SECURITY INVOKER SET search_path = '' AS $$
  SELECT COALESCE(jsonb_agg(checkpoint ORDER BY checkpoint_version), '[]'::jsonb)
    FROM public.athena_cognitive_run_checkpoints
   WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id;
$$;

CREATE OR REPLACE FUNCTION public.athena_list_cognitive_runs(
  p_tenant_id text,
  p_limit integer DEFAULT 200
) RETURNS jsonb
LANGUAGE sql STABLE SECURITY INVOKER SET search_path = '' AS $$
  SELECT COALESCE(jsonb_agg(jsonb_build_object('cognitive_run_id', cognitive_run_id)), '[]'::jsonb)
    FROM (
      SELECT cognitive_run_id
        FROM public.athena_cognitive_runs
       WHERE tenant_id = p_tenant_id
       ORDER BY cognitive_run_id
       LIMIT LEAST(GREATEST(COALESCE(p_limit, 200), 1), 200)
    ) run_rows;
$$;

CREATE OR REPLACE FUNCTION public.athena_append_cognitive_stage_lease_event(
  p_tenant_id text,
  p_cognitive_run_id text,
  p_lease_id text,
  p_expected_version integer,
  p_event jsonb
) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path = '' AS $$
DECLARE
  v_version integer := p_expected_version + 1;
  v_existing public.athena_cognitive_stage_lease_events%ROWTYPE;
  v_latest public.athena_cognitive_stage_lease_events%ROWTYPE;
  v_digest text := p_event->>'event_digest';
  v_prev text := p_event->>'previous_event_digest';
  v_status text := p_event->>'status';
  v_lease_epoch integer := 1;
BEGIN
  IF p_expected_version IS NULL OR p_expected_version < 0 OR v_version > 200 THEN
    RAISE EXCEPTION 'stage_lease_version_invalid';
  END IF;
  IF p_event IS NULL OR jsonb_typeof(p_event) <> 'object'
     OR p_event->>'schema_version' IS DISTINCT FROM 'athena.cognitive_stage_lease_event.v1'
     OR p_event->>'tenant_id' IS DISTINCT FROM p_tenant_id
     OR p_event->>'cognitive_run_id' IS DISTINCT FROM p_cognitive_run_id
     OR p_event->>'lease_id' IS DISTINCT FROM p_lease_id
     OR (p_event->>'lease_version') IS DISTINCT FROM v_version::text
     OR v_digest IS NULL OR length(v_digest) <> 64
     OR v_status IS NULL
     OR v_status NOT IN ('ACTIVE','COMPLETED','ABANDONED','RECOVERY_REQUIRED') THEN
    RAISE EXCEPTION 'stage_lease_event_invalid';
  END IF;
  PERFORM 1 FROM public.athena_cognitive_runs
    WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id
    FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'cognitive_run_not_found';
  END IF;
  SELECT COALESCE(max((h->>'checkpoint_version')::integer), 1)
    INTO v_lease_epoch
    FROM public.athena_cognitive_run_checkpoints c,
         LATERAL jsonb_array_elements(
           COALESCE(c.checkpoint->'lifecycle_history', '[]'::jsonb)
         ) h
   WHERE c.tenant_id = p_tenant_id
     AND c.cognitive_run_id = p_cognitive_run_id
     AND h->>'event' IN ('RUN_INITIALIZED', 'RUN_RESTARTED')
     AND h->>'checkpoint_version' ~ '^[0-9]+$';
  SELECT * INTO v_existing FROM public.athena_cognitive_stage_lease_events
    WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id
      AND lease_id = p_lease_id AND lease_version = v_version;
  IF FOUND THEN
    RETURN jsonb_build_object('created', false, 'event', v_existing.event);
  END IF;
  IF p_expected_version = 0 THEN
    IF v_prev IS NOT NULL THEN
      RAISE EXCEPTION 'stage_lease_chain_start_invalid';
    END IF;
    IF v_status = 'ACTIVE' THEN
      IF EXISTS (
        SELECT 1
          FROM public.athena_cognitive_stage_lease_events e
         WHERE e.tenant_id = p_tenant_id
           AND e.cognitive_run_id = p_cognitive_run_id
           AND e.event->>'stage' = p_event->>'stage'
           AND e.event->>'status' = 'ACTIVE'
           AND e.event->>'engine_run_revision' = p_event->>'engine_run_revision'
           AND e.event->>'checkpoint_version' ~ '^[0-9]+$'
           AND (e.event->>'checkpoint_version')::integer >= v_lease_epoch
           AND e.lease_version = (
             SELECT max(e2.lease_version)
               FROM public.athena_cognitive_stage_lease_events e2
              WHERE e2.tenant_id = e.tenant_id
                AND e2.cognitive_run_id = e.cognitive_run_id
                AND e2.lease_id = e.lease_id
           )
      ) THEN
        RAISE EXCEPTION 'stage_lease_conflict';
      END IF;
    END IF;
  ELSE
    SELECT * INTO v_latest FROM public.athena_cognitive_stage_lease_events
      WHERE tenant_id = p_tenant_id AND cognitive_run_id = p_cognitive_run_id
        AND lease_id = p_lease_id
      ORDER BY lease_version DESC LIMIT 1 FOR UPDATE;
    IF NOT FOUND THEN
      RAISE EXCEPTION 'stage_lease_not_found';
    END IF;
    IF v_latest.lease_version <> p_expected_version THEN
      RAISE EXCEPTION 'stale_stage_lease_version';
    END IF;
    IF v_prev IS DISTINCT FROM v_latest.event_digest THEN
      RAISE EXCEPTION 'stage_lease_previous_digest_mismatch';
    END IF;
  END IF;
  INSERT INTO public.athena_cognitive_stage_lease_events (
    tenant_id, cognitive_run_id, lease_id, lease_version, event_digest,
    previous_event_digest, event
  ) VALUES (
    p_tenant_id, p_cognitive_run_id, p_lease_id, v_version, v_digest,
    v_prev, p_event
  );
  RETURN jsonb_build_object('created', true, 'event', p_event);
END;
$$;

CREATE OR REPLACE FUNCTION public.athena_read_cognitive_stage_lease_events(
  p_tenant_id text,
  p_cognitive_run_id text DEFAULT NULL
) RETURNS jsonb
LANGUAGE sql STABLE SECURITY INVOKER SET search_path = '' AS $$
  SELECT COALESCE(jsonb_agg(event), '[]'::jsonb)
    FROM (
      SELECT event
        FROM public.athena_cognitive_stage_lease_events
       WHERE tenant_id = p_tenant_id
         AND (p_cognitive_run_id IS NULL OR cognitive_run_id = p_cognitive_run_id)
       ORDER BY lease_id, lease_version
       LIMIT 20000
    ) event_rows;
$$;

REVOKE ALL ON FUNCTION public.guard_athena_cognitive_append_only() FROM PUBLIC;
REVOKE ALL ON FUNCTION public.athena_append_cognitive_checkpoint(text,text,integer,jsonb) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.athena_read_cognitive_checkpoints(text,text) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.athena_list_cognitive_runs(text,integer) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.athena_append_cognitive_stage_lease_event(text,text,text,integer,jsonb) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.athena_read_cognitive_stage_lease_events(text,text) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION public.athena_append_cognitive_checkpoint(text,text,integer,jsonb) TO empire_athena_runtime;
GRANT EXECUTE ON FUNCTION public.athena_read_cognitive_checkpoints(text,text) TO empire_athena_runtime;
GRANT EXECUTE ON FUNCTION public.athena_list_cognitive_runs(text,integer) TO empire_athena_runtime;
GRANT EXECUTE ON FUNCTION public.athena_append_cognitive_stage_lease_event(text,text,text,integer,jsonb) TO empire_athena_runtime;
GRANT EXECUTE ON FUNCTION public.athena_read_cognitive_stage_lease_events(text,text) TO empire_athena_runtime;

COMMIT;
