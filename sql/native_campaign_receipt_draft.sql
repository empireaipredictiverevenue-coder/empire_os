-- HELD candidate: role must be separately provisioned by trusted administration.
-- No login, memberships, tenant bindings, or evidence bindings are provisioned here.
BEGIN;
DO $guard$ BEGIN
 IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname='empire_analytics_native_writer'
   AND NOT rolcanlogin AND NOT rolsuper AND NOT rolbypassrls AND NOT rolcreaterole AND NOT rolcreatedb AND NOT rolinherit)
 OR EXISTS (SELECT 1 FROM pg_catalog.pg_auth_members m JOIN pg_catalog.pg_roles r ON r.oid=m.member WHERE r.rolname='empire_analytics_native_writer') THEN
  RAISE EXCEPTION 'NATIVE_UNSAFE_WRITER_ROLE';
 END IF;
END $guard$;
SET LOCAL ROLE empiredb_migrator;
-- Owner provisioned only: exact tuple and evidence; no runtime binding writes.
CREATE TABLE public.empire_analytics_native_bindings (
 tenant_id uuid NOT NULL, property_key text NOT NULL CHECK (property_key='empire-ai.co.uk'),
 host text NOT NULL CHECK (length(host) <= 253 AND host ~ '^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*$'),
 link_slug text NOT NULL CHECK (link_slug ~ '^[A-Za-z0-9_-]{1,128}$'),
 campaign_id text NOT NULL CHECK (campaign_id ~ '^[A-Za-z0-9_-]{1,128}$'),
 session_digest text NOT NULL, evidence_ref text NOT NULL CHECK (evidence_ref ~ '^[A-Za-z0-9_-]{1,128}$'),
 active boolean NOT NULL DEFAULT true,
 PRIMARY KEY (tenant_id,property_key,session_digest,campaign_id,link_slug),
 FOREIGN KEY (tenant_id,property_key,session_digest) REFERENCES public.empire_analytics_sessions
 (tenant_id,property_key,session_digest) ON DELETE CASCADE
);
ALTER TABLE public.empire_analytics_native_bindings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.empire_analytics_native_bindings FORCE ROW LEVEL SECURITY;
CREATE POLICY native_binding_read ON public.empire_analytics_native_bindings FOR SELECT TO empire_analytics_native_writer
 USING (tenant_id=public.empire_current_tenant_id());
CREATE POLICY native_binding_lock ON public.empire_analytics_native_bindings FOR UPDATE TO empire_analytics_native_writer
 USING (tenant_id=public.empire_current_tenant_id()) WITH CHECK (false);
-- Trusted owner provisions and revokes bindings; 055 cascade can remove them.
CREATE POLICY native_binding_owner ON public.empire_analytics_native_bindings TO empiredb_migrator USING (true) WITH CHECK (true);
REVOKE ALL ON public.empire_analytics_native_bindings FROM PUBLIC;
GRANT SELECT, UPDATE ON public.empire_analytics_native_bindings TO empire_analytics_native_writer;
GRANT SELECT, UPDATE ON public.empire_analytics_sessions TO empire_analytics_native_writer;
GRANT SELECT ON public.empire_analytics_consent_decisions TO empire_analytics_native_writer;
GRANT SELECT, INSERT ON public.empire_analytics_event_receipts TO empire_analytics_native_writer;
GRANT EXECUTE ON FUNCTION public.empire_current_tenant_id() TO empire_analytics_native_writer;
CREATE POLICY native_session_read ON public.empire_analytics_sessions FOR SELECT TO empire_analytics_native_writer USING (tenant_id=public.empire_current_tenant_id());
CREATE POLICY native_session_lock ON public.empire_analytics_sessions FOR UPDATE TO empire_analytics_native_writer USING (tenant_id=public.empire_current_tenant_id()) WITH CHECK (false);
CREATE POLICY native_consent_read ON public.empire_analytics_consent_decisions FOR SELECT TO empire_analytics_native_writer USING (tenant_id=public.empire_current_tenant_id());
CREATE POLICY native_receipt_read ON public.empire_analytics_event_receipts FOR SELECT TO empire_analytics_native_writer USING (tenant_id=public.empire_current_tenant_id());
ALTER TABLE public.empire_analytics_event_receipts
 DROP CONSTRAINT empire_analytics_event_receipts_event_kind_check;
ALTER TABLE public.empire_analytics_event_receipts
 ADD CONSTRAINT empire_analytics_event_receipts_event_kind_check CHECK
 (event_kind IN ('page_view','engagement','cta_click','form_start','form_submit_attempt','branded_link_redirect')),
 ADD COLUMN native_payload_sha256 text,
 ADD COLUMN native_campaign_id text,
 ADD COLUMN native_link_slug text,
 ADD COLUMN native_host text,
 ADD CONSTRAINT native_redirect_fields CHECK (
  (event_kind='branded_link_redirect' AND page_key='branded_link_redirect'
   AND native_payload_sha256 ~ '^[a-f0-9]{64}$' AND native_payload_sha256 IS NOT NULL
   AND native_campaign_id ~ '^[A-Za-z0-9_-]{1,128}$' AND native_campaign_id IS NOT NULL
   AND native_link_slug ~ '^[A-Za-z0-9_-]{1,128}$' AND native_link_slug IS NOT NULL
   AND native_host IS NOT NULL AND length(native_host) <= 253 AND native_host ~ '^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*$')
  OR (event_kind <> 'branded_link_redirect' AND native_payload_sha256 IS NULL
      AND native_campaign_id IS NULL AND native_link_slug IS NULL AND native_host IS NULL));
CREATE POLICY empire_analytics_native_insert ON public.empire_analytics_event_receipts
 FOR INSERT TO empire_analytics_native_writer WITH CHECK (tenant_id=public.empire_current_tenant_id());
CREATE FUNCTION public.empire_analytics_native_accept(p_tenant uuid, p_event text, p_session text,
 p_occurred timestamptz, p_payload text, p_campaign text, p_slug text, p_host text, p_page text)
 RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $fn$
DECLARE t uuid; existing public.empire_analytics_event_receipts%ROWTYPE; inserted text;
 s public.empire_analytics_sessions%ROWTYPE; consent_at timestamptz; decision text;
BEGIN
 t := public.empire_current_tenant_id();
 IF t IS NULL OR t IS DISTINCT FROM p_tenant OR p_event IS NULL OR p_event !~ '^[a-f0-9]{64}$'
 OR p_session IS NULL OR p_session !~ '^[a-f0-9]{64}$' OR p_payload IS NULL OR p_payload !~ '^[a-f0-9]{64}$'
 OR p_campaign IS NULL OR p_campaign !~ '^[A-Za-z0-9_-]{1,128}$'
 OR p_slug IS NULL OR p_slug !~ '^[A-Za-z0-9_-]{1,128}$'
 OR p_host IS NULL OR length(p_host)>253 OR p_host !~ '^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*$'
 OR p_page IS DISTINCT FROM 'branded_link_redirect' OR p_occurred IS NULL OR NOT pg_catalog.isfinite(p_occurred)
 THEN RAISE EXCEPTION 'NATIVE_AUTHORITY_OR_INPUT_INVALID'; END IF;
 -- Lock first, including on replay, so revocation serializes with every attempt.
 SELECT * INTO s FROM public.empire_analytics_sessions WHERE tenant_id=t AND property_key='empire-ai.co.uk'
 AND session_digest=p_session FOR UPDATE;
 IF NOT FOUND OR clock_timestamp()<s.opened_at OR clock_timestamp()>=s.expires_at
 OR p_occurred<s.opened_at OR p_occurred>=s.expires_at
 OR p_occurred>clock_timestamp()+interval '1 minute'
 THEN RAISE EXCEPTION 'NATIVE_SESSION_UNVERIFIED'; END IF;
 -- Lock the exact owner-provisioned tuple; deactivation serializes with admission.
 PERFORM 1 FROM public.empire_analytics_native_bindings b WHERE b.tenant_id=t
 AND b.property_key='empire-ai.co.uk' AND b.session_digest=p_session
 AND b.campaign_id=p_campaign AND b.link_slug=p_slug AND b.host=p_host AND b.active FOR SHARE;
 IF NOT FOUND THEN RAISE EXCEPTION 'NATIVE_BINDING_NOT_AUTHORIZED'; END IF;
 SELECT c.decision,c.recorded_at INTO decision,consent_at FROM public.empire_analytics_consent_decisions c WHERE c.tenant_id=t
 AND c.property_key='empire-ai.co.uk' AND c.session_digest=p_session ORDER BY c.revision DESC LIMIT 1;
 IF decision IS DISTINCT FROM 'granted' OR p_occurred<consent_at
 THEN RAISE EXCEPTION 'NATIVE_CONSENT_NOT_GRANTED'; END IF;
 SELECT * INTO existing FROM public.empire_analytics_event_receipts WHERE tenant_id=t
 AND property_key='empire-ai.co.uk' AND event_digest=p_event;
 IF FOUND THEN
  IF existing.event_kind='branded_link_redirect' AND existing.session_digest=p_session
   AND existing.occurred_at=p_occurred AND existing.native_payload_sha256=p_payload
   AND existing.native_campaign_id=p_campaign AND existing.native_link_slug=p_slug AND existing.native_host=p_host
   THEN RETURN 'duplicate'; END IF;
  RETURN 'conflict';
 END IF;
 INSERT INTO public.empire_analytics_event_receipts
 (tenant_id,property_key,event_digest,session_digest,event_kind,page_key,occurred_at,
  native_payload_sha256,native_campaign_id,native_link_slug,native_host)
 VALUES (t,'empire-ai.co.uk',p_event,p_session,'branded_link_redirect',p_page,p_occurred,p_payload,p_campaign,p_slug,p_host)
 ON CONFLICT DO NOTHING RETURNING event_digest INTO inserted;
 IF inserted IS NOT NULL THEN RETURN 'accepted'; END IF;
 -- A different session may race for the same identity; compare after its commit.
 SELECT * INTO existing FROM public.empire_analytics_event_receipts WHERE tenant_id=t
 AND property_key='empire-ai.co.uk' AND event_digest=p_event;
 IF existing.event_kind='branded_link_redirect' AND existing.session_digest=p_session
 AND existing.occurred_at=p_occurred AND existing.native_payload_sha256=p_payload
 AND existing.native_campaign_id=p_campaign AND existing.native_link_slug=p_slug AND existing.native_host=p_host
 THEN RETURN 'duplicate'; END IF;
 RETURN 'conflict';
END $fn$;
REVOKE ALL ON FUNCTION public.empire_analytics_native_accept(uuid,text,text,timestamptz,text,text,text,text,text) FROM PUBLIC;
RESET ROLE;
-- Executing administrator must be able to transfer ownership; this grants no login.
ALTER FUNCTION public.empire_analytics_native_accept(uuid,text,text,timestamptz,text,text,text,text,text) OWNER TO empire_analytics_native_writer;
COMMIT;
-- Rollback proposal, only after intake is stopped and native receipts are handled:
-- revoke login EXECUTE; remove native receipts through approved retention/erasure;
-- drop function and native policies, binding table, native columns/check, then restore
-- the original 054 event_kind check. Revoke dedicated grants and retire role only
-- after checking dependencies and memberships. Never delete retained data silently.
