-- PROPOSED ONLY: owner review required; never a migration. Apply only to a
-- disposable database. Reverse in dependency order: DROP FUNCTION
-- public.calnode_apply_evidence(uuid,uuid,uuid,text,text,text,text,timestamptz,timestamptz);
-- DROP TABLE public.calnode_verified_evidence, public.crm_appointments;
-- Existing identity: prospects.id (000), prospect_entity_links (001), and
-- tenant_business_entity_bindings (037). Tenant UUID is the CRM authenticated
-- tenant, not a prospect column. Active scope must be established by owner at
-- reservation and rechecked for every delivery; this does not grant authority.
CREATE TABLE public.crm_appointments (
 tenant_id uuid NOT NULL, appointment_id uuid NOT NULL,
 prospect_id uuid NOT NULL REFERENCES public.prospects(id) ON DELETE RESTRICT,
 provider text NOT NULL CHECK (provider = 'calnode'),
 provider_booking_id text NOT NULL CHECK (length(btrim(provider_booking_id)) > 0),
 host_id text NOT NULL CHECK (length(btrim(host_id)) > 0),
 event_type_slug text NOT NULL CHECK (length(btrim(event_type_slug)) > 0),
 state text NOT NULL DEFAULT 'reserved' CHECK (state IN ('reserved','confirmed','reconciliation_required')),
 start_at timestamptz, end_at timestamptz,
 PRIMARY KEY (tenant_id, appointment_id),
 UNIQUE (provider, provider_booking_id),
 CHECK ((start_at IS NULL AND end_at IS NULL) OR (start_at IS NOT NULL AND end_at > start_at))
);
CREATE TABLE public.calnode_verified_evidence (
 body_sha256 text PRIMARY KEY CHECK (body_sha256 ~ '^[0-9a-f]{64}$'),
 tenant_id uuid NOT NULL, appointment_id uuid NOT NULL,
 event text NOT NULL CHECK (event IN ('booking.created','booking.cancelled')),
 delivery_id_untrusted text NOT NULL,
 FOREIGN KEY (tenant_id, appointment_id) REFERENCES public.crm_appointments(tenant_id, appointment_id) ON DELETE RESTRICT
);
-- Invoke only through an owner-controlled connection after verify_delivery and
-- binding validation. Do not grant public execution or direct table writes.
CREATE FUNCTION public.calnode_apply_evidence(p_tenant uuid, p_prospect uuid, p_appointment uuid,
 p_booking text, p_event text, p_hash text, p_delivery text, p_start timestamptz, p_end timestamptz)
RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
DECLARE a public.crm_appointments%ROWTYPE; old public.calnode_verified_evidence%ROWTYPE; next_state text;
BEGIN
 IF p_tenant IS DISTINCT FROM public.empire_current_tenant_id() OR p_tenant IS NULL THEN RAISE EXCEPTION 'tenant scope unavailable'; END IF;
 IF p_tenant IS NULL OR p_prospect IS NULL OR p_appointment IS NULL OR p_booking IS NULL OR p_event IS NULL OR p_hash IS NULL OR p_event NOT IN ('booking.created','booking.cancelled') OR p_hash !~ '^[0-9a-f]{64}$'
    OR p_delivery IS NULL OR btrim(p_delivery) = '' OR p_start IS NULL OR p_end IS NULL OR p_end <= p_start THEN
   RAISE EXCEPTION 'invalid evidence'; END IF;
 SELECT * INTO a FROM public.crm_appointments WHERE tenant_id=p_tenant AND appointment_id=p_appointment FOR UPDATE;
 IF NOT FOUND OR a.prospect_id <> p_prospect OR a.provider <> 'calnode' OR a.provider_booking_id <> p_booking THEN
   RAISE EXCEPTION 'binding conflict'; END IF;
 IF NOT EXISTS (SELECT 1 FROM public.prospect_entity_links l JOIN public.tenant_business_entity_bindings b ON b.entity_id=l.entity_id
   WHERE l.prospect_id=p_prospect AND l.active AND b.tenant_id=p_tenant AND b.active
   AND b.valid_from <= now() AND (b.valid_until IS NULL OR b.valid_until > now())) THEN
   RAISE EXCEPTION 'prospect outside tenant scope'; END IF;
 INSERT INTO public.calnode_verified_evidence VALUES (p_hash,p_tenant,p_appointment,p_event,p_delivery)
 ON CONFLICT (tenant_id, appointment_id, body_sha256) DO NOTHING;
 IF NOT FOUND THEN
   SELECT * INTO old FROM public.calnode_verified_evidence WHERE tenant_id=p_tenant AND appointment_id=p_appointment AND body_sha256=p_hash;
   IF old.tenant_id <> p_tenant OR old.appointment_id <> p_appointment OR old.event <> p_event THEN
     RAISE EXCEPTION 'body binding conflict'; END IF;
   RETURN 'duplicate';
 END IF;
 -- A body-signed event has no reliable ordering/freshness. A cancellation, or
 -- conflicting interval, cannot establish current provider state. Never revive.
 next_state := CASE WHEN a.state='reconciliation_required' OR p_event='booking.cancelled'
   OR (a.start_at IS NOT NULL AND (a.start_at <> p_start OR a.end_at <> p_end))
   THEN 'reconciliation_required' ELSE 'confirmed' END;
 UPDATE public.crm_appointments SET state=next_state,
   start_at=COALESCE(start_at,p_start), end_at=COALESCE(end_at,p_end)
 WHERE tenant_id=p_tenant AND appointment_id=p_appointment;
 RETURN next_state;
END $$;
REVOKE ALL ON FUNCTION public.calnode_apply_evidence(uuid,uuid,uuid,text,text,text,text,timestamptz,timestamptz) FROM PUBLIC;

-- Candidate transaction API: grant EXECUTE only to a dedicated trusted service
-- role after owner review. The tenant comes from the existing session_user
-- resolver; a caller-set GUC or supplied tenant is never authoritative.
ALTER TABLE public.crm_appointments ALTER COLUMN provider_booking_id DROP NOT NULL;
ALTER TABLE public.crm_appointments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.crm_appointments FORCE ROW LEVEL SECURITY;
ALTER TABLE public.calnode_verified_evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.calnode_verified_evidence FORCE ROW LEVEL SECURITY;
REVOKE ALL ON public.crm_appointments, public.calnode_verified_evidence FROM PUBLIC;

-- Evidence digest is scoped to its appointment: identical signed payloads in
-- independent provider installations cannot suppress each other's events.
ALTER TABLE public.calnode_verified_evidence DROP CONSTRAINT calnode_verified_evidence_pkey;
ALTER TABLE public.calnode_verified_evidence ADD PRIMARY KEY (tenant_id, appointment_id, body_sha256);
CREATE POLICY appointment_tenant ON public.crm_appointments
 USING (tenant_id = public.empire_current_tenant_id())
 WITH CHECK (tenant_id = public.empire_current_tenant_id());
CREATE POLICY evidence_tenant ON public.calnode_verified_evidence
 USING (tenant_id = public.empire_current_tenant_id())
 WITH CHECK (tenant_id = public.empire_current_tenant_id());

CREATE FUNCTION public.calnode_reserve(p_tenant uuid, p_prospect uuid, p_appointment uuid,
 p_host text, p_slug text) RETURNS text LANGUAGE plpgsql SECURITY DEFINER
 SET search_path = pg_catalog, public AS $$
BEGIN
 IF p_tenant IS DISTINCT FROM public.empire_current_tenant_id() OR p_tenant IS NULL THEN
   RAISE EXCEPTION 'tenant scope unavailable'; END IF;
 IF NOT EXISTS (SELECT 1 FROM public.prospect_entity_links l JOIN public.tenant_business_entity_bindings b ON b.entity_id=l.entity_id
   WHERE l.prospect_id=p_prospect AND l.active AND b.tenant_id=p_tenant AND b.active
   AND b.valid_from <= now() AND (b.valid_until IS NULL OR b.valid_until > now())) THEN
   RAISE EXCEPTION 'prospect outside tenant scope'; END IF;
 INSERT INTO public.crm_appointments(tenant_id,appointment_id,prospect_id,provider,host_id,event_type_slug)
 VALUES (p_tenant,p_appointment,p_prospect,'calnode',p_host,p_slug);
 RETURN 'reserved';
END $$;

CREATE FUNCTION public.calnode_bind(p_tenant uuid, p_prospect uuid, p_appointment uuid,
 p_host text, p_slug text, p_booking text, p_start timestamptz, p_end timestamptz)
 RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
DECLARE a public.crm_appointments%ROWTYPE;
BEGIN
 IF p_tenant IS DISTINCT FROM public.empire_current_tenant_id() OR p_tenant IS NULL THEN
   RAISE EXCEPTION 'tenant scope unavailable'; END IF;
 IF p_booking IS NULL OR btrim(p_booking) = '' OR p_start IS NULL OR p_end IS NULL OR p_end <= p_start THEN
   RAISE EXCEPTION 'invalid provider result'; END IF;
 SELECT * INTO a FROM public.crm_appointments WHERE tenant_id=p_tenant AND appointment_id=p_appointment FOR UPDATE;
 IF NOT FOUND OR a.prospect_id <> p_prospect OR a.host_id <> p_host OR a.event_type_slug <> p_slug THEN
   RAISE EXCEPTION 'binding conflict'; END IF;
 IF NOT EXISTS (SELECT 1 FROM public.prospect_entity_links l JOIN public.tenant_business_entity_bindings b ON b.entity_id=l.entity_id
   WHERE l.prospect_id=p_prospect AND l.active AND b.tenant_id=p_tenant AND b.active
   AND b.valid_from <= now() AND (b.valid_until IS NULL OR b.valid_until > now())) THEN
   RAISE EXCEPTION 'prospect outside tenant scope'; END IF;
 IF a.provider_booking_id IS NOT NULL THEN
   IF a.provider_booking_id=p_booking AND a.start_at=p_start AND a.end_at=p_end THEN RETURN 'duplicate'; END IF;
   UPDATE public.crm_appointments SET state='reconciliation_required' WHERE tenant_id=p_tenant AND appointment_id=p_appointment;
   RETURN 'reconciliation_required';
 END IF;
 IF a.state <> 'reconciliation_required' OR NOT a.submission_started OR a.start_at IS DISTINCT FROM p_start OR a.end_at IS DISTINCT FROM p_end THEN RETURN 'reconciliation_required'; END IF;
 BEGIN
   UPDATE public.crm_appointments SET provider_booking_id=p_booking, start_at=p_start, end_at=p_end, state='confirmed'
    WHERE tenant_id=p_tenant AND appointment_id=p_appointment;
 EXCEPTION WHEN unique_violation THEN
   UPDATE public.crm_appointments SET state='reconciliation_required' WHERE tenant_id=p_tenant AND appointment_id=p_appointment;
   RETURN 'reconciliation_required';
 END;
 RETURN 'confirmed';
END $$;
CREATE FUNCTION public.calnode_hold(p_tenant uuid, p_appointment uuid) RETURNS void
 LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
BEGIN
 IF p_tenant IS DISTINCT FROM public.empire_current_tenant_id() OR p_tenant IS NULL THEN RAISE EXCEPTION 'tenant scope unavailable'; END IF;
 UPDATE public.crm_appointments SET state='reconciliation_required' WHERE tenant_id=p_tenant AND appointment_id=p_appointment;
 IF NOT FOUND THEN RAISE EXCEPTION 'appointment unavailable'; END IF;
END $$;
REVOKE ALL ON FUNCTION public.calnode_reserve(uuid,uuid,uuid,text,text),
 public.calnode_bind(uuid,uuid,uuid,text,text,text,timestamptz,timestamptz),
 public.calnode_hold(uuid,uuid) FROM PUBLIC;

-- Execution contract, proposed only. The owner must implement the following
-- authoritative, fail-closed function against current CRM identity, purpose-specific
-- scheduling consent and current calendar/host rights. It must not derive consent
-- from email/sms/voice/a2a consent, or trust request/caller assertions:
-- owner_scheduling_authorized(tenant uuid, prospect uuid, appointment uuid,
--   host text, slug text, start_at timestamptz, end_at timestamptz,
--   evidence_ref text) RETURNS boolean. It must verify issuer, purpose, exact
-- scope, expiry and revocation for both scheduling authorization and host rights.
-- No production implementation or evidence is supplied by this candidate.
ALTER TABLE public.crm_appointments ADD COLUMN reservation_key text;
ALTER TABLE public.crm_appointments ADD COLUMN scheduling_evidence_ref text;
ALTER TABLE public.crm_appointments ADD COLUMN submission_started boolean NOT NULL DEFAULT false;
ALTER TABLE public.crm_appointments ADD CONSTRAINT reservation_key_unique UNIQUE (provider, reservation_key);
ALTER TABLE public.crm_appointments ADD CONSTRAINT reservation_key_nonempty CHECK (reservation_key IS NULL OR length(btrim(reservation_key)) > 0);
DROP FUNCTION public.calnode_reserve(uuid,uuid,uuid,text,text);

CREATE FUNCTION public.calnode_reserve(p_tenant uuid, p_prospect uuid, p_appointment uuid,
 p_host text, p_slug text, p_start timestamptz, p_end timestamptz, p_evidence text, p_key text)
 RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
BEGIN
 IF p_tenant IS NULL OR p_tenant IS DISTINCT FROM public.empire_current_tenant_id() THEN RAISE EXCEPTION 'tenant scope unavailable'; END IF;
 IF p_prospect IS NULL OR p_appointment IS NULL OR p_host IS NULL OR btrim(p_host)='' OR p_slug IS NULL OR btrim(p_slug)=''
 OR p_start IS NULL OR p_end IS NULL OR p_end<=p_start OR p_evidence IS NULL OR btrim(p_evidence)=''
 OR p_key IS NULL OR btrim(p_key)='' OR length(p_key)>255 THEN RAISE EXCEPTION 'invalid reservation'; END IF;
 IF NOT EXISTS (SELECT 1 FROM public.prospect_entity_links l JOIN public.tenant_business_entity_bindings b ON b.entity_id=l.entity_id
 WHERE l.prospect_id=p_prospect AND l.active AND b.tenant_id=p_tenant AND b.active AND b.valid_from<=clock_timestamp() AND (b.valid_until IS NULL OR b.valid_until>clock_timestamp()))
 OR public.owner_scheduling_authorized(p_tenant,p_prospect,p_appointment,p_host,p_slug,p_start,p_end,p_evidence) IS DISTINCT FROM true THEN
 RAISE EXCEPTION 'scheduling authority unavailable'; END IF;
 INSERT INTO public.crm_appointments(tenant_id,appointment_id,prospect_id,provider,host_id,event_type_slug,start_at,end_at,scheduling_evidence_ref,reservation_key)
 VALUES(p_tenant,p_appointment,p_prospect,'calnode',p_host,p_slug,p_start,p_end,p_evidence,p_key);
 RETURN 'reserved';
END $$;

-- Commits a single submission claim before network I/O. A crash or uncertain
-- response leaves a durable hold; retry requires owner reconciliation, never a new key.
CREATE FUNCTION public.calnode_claim_submission(p_tenant uuid, p_appointment uuid)
 RETURNS TABLE(prospect_id uuid, host_id text, event_type_slug text, start_at timestamptz, end_at timestamptz, reservation_key text)
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
DECLARE a public.crm_appointments%ROWTYPE;
BEGIN
 IF p_tenant IS NULL OR p_tenant IS DISTINCT FROM public.empire_current_tenant_id() THEN RAISE EXCEPTION 'tenant scope unavailable'; END IF;
 SELECT * INTO a FROM public.crm_appointments x WHERE x.tenant_id=p_tenant AND x.appointment_id=p_appointment FOR UPDATE;
 IF NOT FOUND OR a.state <> 'reserved' OR a.submission_started OR a.reservation_key IS NULL OR a.scheduling_evidence_ref IS NULL THEN RAISE EXCEPTION 'reservation unavailable'; END IF;
 IF NOT EXISTS (SELECT 1 FROM public.prospect_entity_links l JOIN public.tenant_business_entity_bindings b ON b.entity_id=l.entity_id
 WHERE l.prospect_id=a.prospect_id AND l.active AND b.tenant_id=p_tenant AND b.active AND b.valid_from<=clock_timestamp() AND (b.valid_until IS NULL OR b.valid_until>clock_timestamp()))
 OR public.owner_scheduling_authorized(a.tenant_id,a.prospect_id,a.appointment_id,a.host_id,a.event_type_slug,a.start_at,a.end_at,a.scheduling_evidence_ref) IS DISTINCT FROM true THEN
 RAISE EXCEPTION 'scheduling authority unavailable'; END IF;
 UPDATE public.crm_appointments x SET submission_started=true, state='reconciliation_required' WHERE x.tenant_id=p_tenant AND x.appointment_id=p_appointment;
 RETURN QUERY SELECT a.prospect_id,a.host_id,a.event_type_slug,a.start_at,a.end_at,a.reservation_key;
END $$;
REVOKE ALL ON FUNCTION public.calnode_reserve(uuid,uuid,uuid,text,text,timestamptz,timestamptz,text,text), public.calnode_claim_submission(uuid,uuid) FROM PUBLIC;

-- Native scheduling candidate. Request data alone is never consent. This draft
-- is not a migration and does not provide production authorization records.
ALTER TABLE public.crm_appointments DROP CONSTRAINT crm_appointments_provider_check;
ALTER TABLE public.crm_appointments ADD CONSTRAINT crm_appointments_provider_check CHECK (provider IN ('calnode','native'));
ALTER TABLE public.crm_appointments DROP CONSTRAINT crm_appointments_state_check;
ALTER TABLE public.crm_appointments ADD CONSTRAINT crm_appointments_state_check CHECK (state IN ('reserved','confirmed','reconciliation_required','cancelled'));
-- Owner provisioning is intentionally absent outside the disposable fixture. Only an
-- existing dedicated owner authority may receive INSERT/UPDATE on this table;
-- service callers receive no table privileges. Records are exact-scope grants.
CREATE TABLE public.owner_appointment_authorizations (
 tenant_id uuid NOT NULL, evidence_ref text NOT NULL CHECK (length(btrim(evidence_ref)) BETWEEN 1 AND 255),
 prospect_id uuid NOT NULL, appointment_id uuid NOT NULL, host_id text NOT NULL CHECK (length(btrim(host_id)) BETWEEN 1 AND 255),
 event_type_slug text NOT NULL CHECK (length(btrim(event_type_slug)) BETWEEN 1 AND 255),
 start_at timestamptz NOT NULL, end_at timestamptz NOT NULL CHECK (end_at > start_at),
 expires_at timestamptz NOT NULL, revoked_at timestamptz,
 PRIMARY KEY (tenant_id, evidence_ref)
);
REVOKE ALL ON public.owner_appointment_authorizations FROM PUBLIC;
CREATE FUNCTION public.owner_appointment_authorized(t uuid,p uuid,a uuid,h text,s text,st timestamptz,en timestamptz,e text)
 RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
BEGIN
 -- Row lock orders revocation against the appointment transaction.
 PERFORM 1 FROM public.owner_appointment_authorizations x
 WHERE (x.tenant_id,x.prospect_id,x.appointment_id,x.host_id,x.event_type_slug,x.start_at,x.end_at,x.evidence_ref)=(t,p,a,h,s,st,en,e)
 AND x.expires_at>clock_timestamp() AND x.revoked_at IS NULL FOR SHARE;
 RETURN FOUND;
END $$;
REVOKE ALL ON FUNCTION public.owner_appointment_authorized(uuid,uuid,uuid,text,text,timestamptz,timestamptz,text) FROM PUBLIC;
CREATE TABLE public.native_appointment_requests (
 tenant_id uuid NOT NULL, request_key text NOT NULL CHECK (length(btrim(request_key)) BETWEEN 1 AND 255),
 request jsonb NOT NULL, result text NOT NULL,
 PRIMARY KEY (tenant_id, request_key)
);
REVOKE ALL ON public.native_appointment_requests FROM PUBLIC;
CREATE EXTENSION IF NOT EXISTS btree_gist;
ALTER TABLE public.crm_appointments ADD CONSTRAINT native_active_interval_exclusion
 EXCLUDE USING gist (tenant_id WITH =, host_id WITH =, tstzrange(start_at,end_at,'[)') WITH &&)
 WHERE (provider='native' AND state IN ('reserved','confirmed','reconciliation_required') AND start_at IS NOT NULL);
-- Mixed provider rows for a tenant/host are prohibited, including historical
-- rows. The exclusion constraint closes concurrent first-write races at every
-- isolation level. Legacy-only overlap behavior remains unchanged.
ALTER TABLE public.crm_appointments ADD CONSTRAINT appointment_provider_boundary
 EXCLUDE USING gist (tenant_id WITH =, host_id WITH =, provider WITH <>);

CREATE FUNCTION public.native_identity_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id OR NEW.host_id IS DISTINCT FROM OLD.host_id THEN
  RAISE EXCEPTION 'appointment identity immutable';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER appointment_identity_immutable BEFORE UPDATE ON public.crm_appointments
 FOR EACH ROW EXECUTE FUNCTION public.native_identity_immutable();

-- All native mutations for a tenant are serialized. This also serializes the
-- tenant-wide idempotency key check, including different hosts and appointments.
-- Direct writes must remain revoked; all native writes go through this function.
CREATE FUNCTION public.native_appointment(p_tenant uuid, p_action text, p_key text,
 p_appointment uuid, p_prospect uuid, p_host text, p_slug text,
 p_start timestamptz, p_end timestamptz, p_evidence text)
 RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
DECLARE a public.crm_appointments%ROWTYPE; prior public.native_appointment_requests%ROWTYPE; request jsonb; result text;
BEGIN
 IF p_tenant IS NULL OR p_tenant IS DISTINCT FROM public.empire_current_tenant_id() THEN RAISE EXCEPTION 'tenant scope unavailable'; END IF;
 IF p_action IS NULL OR p_action NOT IN ('book','reschedule','cancel') OR p_key IS NULL OR btrim(p_key)='' OR length(p_key)>255 OR p_appointment IS NULL THEN RAISE EXCEPTION 'invalid request'; END IF;
 -- Canonical JSONB equality compares the complete request; timestamps are
 -- normalized to instants by PostgreSQL.
 request := jsonb_build_array(p_action,p_appointment,p_prospect,p_host,p_slug,
   CASE WHEN p_start IS NULL THEN NULL ELSE extract(epoch FROM p_start) END,
   CASE WHEN p_end IS NULL THEN NULL ELSE extract(epoch FROM p_end) END,p_evidence);
 PERFORM pg_advisory_xact_lock(hashtextextended(p_tenant::text, 841902));
 SELECT * INTO prior FROM public.native_appointment_requests WHERE tenant_id=p_tenant AND request_key=p_key;
 IF FOUND THEN
  IF prior.request IS DISTINCT FROM request THEN RAISE EXCEPTION 'idempotency conflict'; END IF;
  RETURN prior.result;
 END IF;
 SELECT * INTO a FROM public.crm_appointments WHERE tenant_id=p_tenant AND appointment_id=p_appointment FOR UPDATE;
 IF p_action='book' THEN
  IF FOUND THEN RAISE EXCEPTION 'appointment exists'; END IF;
 ELSE
  IF NOT FOUND OR a.provider <> 'native' OR a.state <> 'confirmed' THEN RAISE EXCEPTION 'appointment unavailable'; END IF;
  IF p_prospect IS DISTINCT FROM a.prospect_id OR p_host IS DISTINCT FROM a.host_id OR p_slug IS DISTINCT FROM a.event_type_slug THEN RAISE EXCEPTION 'binding conflict'; END IF;
 END IF;
 IF NOT EXISTS (SELECT 1 FROM public.prospect_entity_links l JOIN public.tenant_business_entity_bindings b ON b.entity_id=l.entity_id
  WHERE l.prospect_id=p_prospect AND l.active AND b.tenant_id=p_tenant AND b.active AND b.valid_from<=clock_timestamp() AND (b.valid_until IS NULL OR b.valid_until>clock_timestamp())) THEN RAISE EXCEPTION 'prospect outside tenant scope'; END IF;
 IF p_action <> 'cancel' THEN
  IF p_host IS NULL OR btrim(p_host)='' OR p_slug IS NULL OR btrim(p_slug)='' OR p_start IS NULL OR p_end IS NULL OR p_end<=p_start OR p_evidence IS NULL OR btrim(p_evidence)='' THEN RAISE EXCEPTION 'invalid appointment'; END IF;
  IF public.owner_appointment_authorized(p_tenant,p_prospect,p_appointment,p_host,p_slug,p_start,p_end,p_evidence) IS DISTINCT FROM true THEN RAISE EXCEPTION 'appointment authority unavailable'; END IF;
  IF EXISTS (SELECT 1 FROM public.crm_appointments x WHERE x.tenant_id=p_tenant AND x.host_id=p_host AND x.appointment_id<>p_appointment AND x.state IN ('confirmed','reserved','reconciliation_required') AND x.start_at IS NOT NULL AND tstzrange(x.start_at,x.end_at,'[)') && tstzrange(p_start,p_end,'[)')) THEN RAISE EXCEPTION 'appointment overlap'; END IF;
 END IF;
 result := CASE WHEN p_action='cancel' THEN 'cancelled' ELSE 'confirmed' END;
 IF p_action='book' THEN
  INSERT INTO public.crm_appointments(tenant_id,appointment_id,prospect_id,provider,host_id,event_type_slug,state,start_at,end_at,scheduling_evidence_ref)
  VALUES(p_tenant,p_appointment,p_prospect,'native',p_host,p_slug,result,p_start,p_end,p_evidence);
 ELSE
  UPDATE public.crm_appointments SET state=result,
   start_at=CASE WHEN p_action='reschedule' THEN p_start ELSE start_at END,
   end_at=CASE WHEN p_action='reschedule' THEN p_end ELSE end_at END,
   scheduling_evidence_ref=CASE WHEN p_action='reschedule' THEN p_evidence ELSE scheduling_evidence_ref END
  WHERE tenant_id=p_tenant AND appointment_id=p_appointment;
 END IF;
 INSERT INTO public.native_appointment_requests VALUES (p_tenant,p_key,request,result);
 RETURN result;
END $$;
REVOKE ALL ON FUNCTION public.native_appointment(uuid,text,text,uuid,uuid,text,text,timestamptz,timestamptz,text) FROM PUBLIC;
