-- HELD: exact relationship-first proposal capability; original commercial RPC unchanged.
-- DBA owner must separately provision a dedicated tenant-bound login for the existing
-- acquisition execution owner. No login, password, tenant binding or send grant here.
BEGIN;
SET LOCAL ROLE empiredb_migrator;
SET LOCAL statement_timeout='10s';
SET LOCAL lock_timeout='3s';
DO $guard$
BEGIN
 IF current_database() NOT IN ('empiredb','relationship_capability_fixture') THEN
  RAISE EXCEPTION 'wrong database';
 END IF;
 IF to_regprocedure('public.propose_relationship_first_contact(uuid,text,text,text,text,text,timestamptz,jsonb)') IS NOT NULL
    OR EXISTS(SELECT 1 FROM pg_roles WHERE rolname='empire_relationship_proposer') THEN
  RAISE EXCEPTION 'existing capability reconcile first';
 END IF;
 IF to_regprocedure('public.empire_current_tenant_id()') IS NULL
    OR to_regprocedure('public.empire_crm_prospect_authorized(uuid)') IS NULL
    OR to_regprocedure('public.propose_reviewed_outbound_intent(uuid,text,text,text,text,text,timestamptz,jsonb)') IS NULL
    OR to_regprocedure('public.propose_outbound_intent(uuid,uuid,uuid,uuid,text,text,text,text,text,text,text,text,timestamptz,jsonb)') IS NULL THEN
  RAISE EXCEPTION 'original canonical functions missing';
 END IF;
END $guard$;
-- Role creation is a separately authorized DBA operation, not a migrator grant.
RESET ROLE;
CREATE ROLE empire_relationship_proposer NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOREPLICATION;
GRANT USAGE ON SCHEMA public TO empire_relationship_proposer;
SET LOCAL ROLE empiredb_migrator;
CREATE FUNCTION public.propose_relationship_first_contact(p_review_id uuid, p_subject text, p_body_text text, p_body_html text, p_idempotency_key text, p_proposed_by text, p_expires_at timestamp with time zone, p_metadata jsonb DEFAULT '{}'::jsonb)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
DECLARE
    r public.buyer_candidate_reviews%ROWTYPE;
    result jsonb;
    merged jsonb;
    relationship_only boolean := false;
    v_kind text;
    v_email text;
    v_domain text;
    v_tenant uuid;
    v_contact jsonb;
    v_source text;
    v_existing public.outbound_intents%ROWTYPE;
    v_idem text;
BEGIN
    IF NOT pg_catalog.pg_has_role(session_user,'empire_relationship_proposer'::pg_catalog.regrole,'MEMBER') THEN
      RAISE EXCEPTION 'authenticated relationship proposer required';
    END IF;
    IF p_metadata->>'proposal_kind' IS DISTINCT FROM 'relationship_first_contact' THEN
      RAISE EXCEPTION 'relationship proposal only';
    END IF;
    SELECT * INTO r
    FROM public.buyer_candidate_reviews
    WHERE id=p_review_id
    FOR UPDATE;

    IF NOT FOUND THEN
      RAISE EXCEPTION 'buyer candidate review not found';
    END IF;
    IF r.status<>'approved' THEN
      RAISE EXCEPTION 'approved buyer candidate review required';
    END IF;
    IF r.reviewed_at IS NULL
       OR r.reviewed_at < clock_timestamp()-interval '7 days' THEN
      RAISE EXCEPTION 'fresh buyer candidate approval required';
    END IF;
    v_kind := COALESCE(p_metadata->>'proposal_kind','');
    IF v_kind NOT IN ('','relationship_first_contact') THEN
      RAISE EXCEPTION 'unsupported proposal kind';
    END IF;
    relationship_only := v_kind='relationship_first_contact';
    IF NOT relationship_only AND COALESCE(lower(r.evidence->>'outreach_ready'),'false') <> 'true' THEN
      RAISE EXCEPTION 'outreach-ready evidence required';
    END IF;
    IF COALESCE(lower(r.evidence->>'contact_personhood_valid'),'false') <> 'true'
       OR COALESCE(lower(r.evidence->>'has_named_contact'),'false') <> 'true' THEN
      RAISE EXCEPTION 'verified contact personhood required';
    END IF;

    IF relationship_only THEN
      -- A preparation request is not a commercial approval or a send claim.
      -- The restricted definer accepts only the original tenant-bound proposer.
      IF r.evidence->'review_ready' IS DISTINCT FROM 'true'::jsonb
         OR r.evidence->'outreach_ready' IS DISTINCT FROM 'false'::jsonb
         OR r.evidence->'buyer_intent_verified' IS DISTINCT FROM 'false'::jsonb
         OR r.evidence->'commercial_offer_review_required' IS DISTINCT FROM 'true'::jsonb
         OR r.evidence->'human_approval_required' IS DISTINCT FROM 'true'::jsonb
         OR r.evidence->>'send_authority' IS DISTINCT FROM 'none'
         OR r.company_score<70 OR r.decision_score<0.70
         OR r.entity_id IS NULL OR r.reviewed_at>clock_timestamp() THEN
        RAISE EXCEPTION 'approved contact-only evidence required';
      END IF;
      -- The original authenticated tenant resolver, not request metadata,
      -- supplies scope. Unbound global application callers remain held.
      v_tenant := public.empire_current_tenant_id();
      IF v_tenant IS NULL OR public.empire_crm_prospect_authorized(r.prospect_id) IS DISTINCT FROM true THEN
        RAISE EXCEPTION 'authenticated tenant scope required';
      END IF;
      IF (SELECT count(*) FROM public.prospect_entity_links l
          JOIN public.tenant_business_entity_bindings t ON t.entity_id=l.entity_id
          WHERE l.prospect_id=r.prospect_id AND l.entity_id=r.entity_id
            AND l.active AND l.evidence<>'{}'::jsonb AND t.tenant_id=v_tenant
            AND t.active AND t.binding_kind='prospect'
            AND length(btrim(t.evidence_ref))>0 AND t.valid_from<=clock_timestamp()
            AND (t.valid_until IS NULL OR t.valid_until>clock_timestamp()))<>1 THEN
        RAISE EXCEPTION 'exact evidenced tenant binding required';
      END IF;
      IF NOT EXISTS(SELECT 1 FROM public.buyer_candidate_review_events e
        WHERE e.review_id=r.id AND e.event_type='approved'
          AND e.payload->'candidate_only'='true'::jsonb
          AND e.payload->'outbound_authorized'='false'::jsonb
          AND length(btrim(COALESCE(e.payload->>'authenticated_session','')))>0
          AND e.occurred_at>=r.reviewed_at AND e.occurred_at<=clock_timestamp()) THEN
        RAISE EXCEPTION 'original contact-only approval event required';
      END IF;
      v_email:=lower(btrim(r.contact_email));
      v_domain:=split_part(v_email,'@',2);
      IF v_email !~ '^[^@[:space:]]+@[^@[:space:]]+[.][^@[:space:]]+$' THEN
        RAISE EXCEPTION 'exact named contact required';
      END IF;
      SELECT item INTO v_contact FROM jsonb_array_elements(
        CASE WHEN jsonb_typeof(r.evidence->'verified_contacts')='array'
        THEN r.evidence->'verified_contacts' ELSE '[]'::jsonb END) AS c(item)
      WHERE lower(btrim(item->>'email'))=v_email
        AND item->'bound_to_decision_maker'='true'::jsonb
        AND item->'has_mx'='true'::jsonb AND item->'is_valid'='true'::jsonb
        AND item->'is_disposable'='false'::jsonb AND item->'is_role_address'='false'::jsonb
        AND item->>'source' IN ('official_site','official_site_current','public_record','press_release')
        AND CASE WHEN jsonb_typeof(item->'confidence')='number' THEN (item->>'confidence')::numeric>=0.70 ELSE false END
      LIMIT 1;
      IF v_contact IS NULL THEN RAISE EXCEPTION 'exact contact evidence required'; END IF;
      -- Local draft proofs are references for independent review, not
      -- authoritative facts about suppression, sender or buyer acceptance.
      IF jsonb_typeof(p_metadata) IS DISTINCT FROM 'object'
        OR (p_metadata - ARRAY['proposal_kind','source_ref','source_receipt_sha256','copy_draft_id','gmail_draft_id','gmail_raw_sha256','assessment_receipt_sha256']::text[]) <> '{}'::jsonb
        OR COALESCE(p_metadata->>'copy_draft_id','') !~ '^copy-sha256:[0-9a-f]{64}$'
        OR COALESCE(p_metadata->>'source_receipt_sha256','') !~ '^[0-9a-f]{64}$'
        OR COALESCE(p_metadata->>'gmail_raw_sha256','') !~ '^[0-9a-f]{64}$'
        OR COALESCE(p_metadata->>'assessment_receipt_sha256','') !~ '^[0-9a-f]{64}$'
        OR COALESCE(p_metadata->>'gmail_draft_id','') !~ '^[a-zA-Z0-9_-]{8,100}$' THEN
        RAISE EXCEPTION 'bounded relationship review references required';
      END IF;
      v_source:=p_metadata->>'source_ref';
      IF v_source IS NULL OR v_source NOT LIKE 'https://%'
         OR length(v_source)>400 OR v_source IS DISTINCT FROM r.evidence->>'published_email_source_url'
         OR strpos(p_body_text,v_source)=0 THEN
        RAISE EXCEPTION 'original source reference required in exact copy';
      END IF;
      IF p_subject IS NULL OR p_body_text IS NULL OR p_body_html IS NULL
         OR length(btrim(COALESCE(p_subject,''))) NOT BETWEEN 1 AND 160
         OR length(COALESCE(p_body_text,'')) NOT BETWEEN 160 AND 5000
         OR length(COALESCE(p_body_html,'')) NOT BETWEEN 1 AND 30000
         OR strpos(lower(p_body_text),'opt out')=0
         OR strpos(lower(p_body_text),'founder, empire ai')=0
         OR (length(p_body_text)-length(replace(p_body_text,'?','')))<>1
         OR (lower(p_subject||' '||p_body_text) ~ '(paid pilot|book a meeting|schedule a demo|buy our|our pricing|guaranteed revenue|our platform|our product|checkout|calendar link)')
         OR (p_body_text ~ '[$£€][[:space:]]*[0-9]') THEN
        RAISE EXCEPTION 'noncommercial first-contact copy required';
      END IF;
      IF p_expires_at IS NULL OR p_expires_at<=clock_timestamp()+interval '5 minutes'
         OR p_expires_at>clock_timestamp()+interval '24 hours' THEN
        RAISE EXCEPTION 'bounded relationship proposal expiry required';
      END IF;
      -- Stable identity across attempts, not caller-generated retry IDs.
      v_idem:='relationship-first:'||r.id::text||':'||
        pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(
          length(p_subject)::text||':'||p_subject||
          length(p_body_text)::text||':'||p_body_text||
          length(p_body_html)::text||':'||p_body_html,'UTF8')),'hex');
      IF p_proposed_by IS DISTINCT FROM 'relationship_review_specialist' THEN
        RAISE EXCEPTION 'original relationship proposal actor required';
      END IF;
      -- Serialize competing relationship-first preparation for this domain.
      -- The original independent send-claim duplicate gate is untouched.
      PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('relationship-first:'||v_domain,0));
      IF p_idempotency_key IS DISTINCT FROM v_idem THEN
        RAISE EXCEPTION 'exact relationship proposal idempotency required';
      END IF;
      IF EXISTS(SELECT 1 FROM public.outbound_suppressions s
        WHERE lower(btrim(s.normalized_contact)) IN (v_email,v_domain,'@'||v_domain)) THEN
        RAISE EXCEPTION 'recipient or domain suppressed';
      END IF;
      SELECT * INTO v_existing FROM public.outbound_intents WHERE idempotency_key=v_idem;
      IF FOUND THEN
        IF v_existing.prospect_id IS DISTINCT FROM r.prospect_id
           OR v_existing.entity_id IS DISTINCT FROM r.entity_id
           OR v_existing.normalized_recipient IS DISTINCT FROM v_email
           OR v_existing.subject IS DISTINCT FROM p_subject
           OR v_existing.body_text IS DISTINCT FROM p_body_text
           OR v_existing.body_html IS DISTINCT FROM p_body_html
           OR v_existing.offer_key IS NOT NULL
           OR v_existing.metadata->>'buyer_candidate_review_id' IS DISTINCT FROM r.id::text
           OR v_existing.metadata->>'proposal_kind' IS DISTINCT FROM 'relationship_first_contact' THEN
          RAISE EXCEPTION 'relationship proposal replay mismatch';
        END IF;
        RETURN jsonb_build_object('decision','existing','intent_id',v_existing.id,'status',v_existing.status,
          'buyer_candidate_review_id',r.id,'proposal_kind','relationship_first_contact',
          'outbound_authorized',false,'actual_revenue',false);
      END IF;
      -- All earlier same-domain intents are held for original owner reconciliation.
      IF EXISTS(SELECT 1 FROM public.outbound_intents i WHERE i.channel='email'
          AND lower(split_part(btrim(i.normalized_recipient),'@',2))=v_domain) THEN
        RAISE EXCEPTION 'existing domain history requires reconciliation';
      END IF;
    END IF;

    merged := COALESCE(p_metadata,'{}'::jsonb) || jsonb_build_object(
      'buyer_candidate_review_id',r.id,
      'decision_score',r.decision_score,
      'company_score',r.company_score,
      'candidate_evidence',r.evidence
    ) || CASE WHEN relationship_only THEN jsonb_build_object(
      'proposal_session',session_user,
      'commercial_buyer_intent_verified',false,
      'outbound_authorized',false,
      'director_signature_verified',false,
      'founder_send_approval',false
    ) ELSE '{}'::jsonb END;

    result := public.propose_outbound_intent(
      r.entity_id,
      r.prospect_id,
      NULL,
      NULL,
      'email',
      r.contact_email,
      p_subject,
      p_body_text,
      p_body_html,
      CASE WHEN relationship_only THEN NULL ELSE r.offer_key END,
      p_idempotency_key,
      p_proposed_by,
      p_expires_at,
      merged
    );

    IF relationship_only AND (result->>'status' IS DISTINCT FROM 'pending_approval'
       OR result->>'decision' IS DISTINCT FROM 'proposed') THEN
      RAISE EXCEPTION 'relationship proposal did not produce new pending intent';
    END IF;

    INSERT INTO public.buyer_candidate_review_events(
      review_id,event_type,actor,payload
    )
    VALUES(
      r.id,
      'outbound_proposed',
      trim(p_proposed_by),
      jsonb_build_object('intent_id',result->>'intent_id')
    );

    RETURN result || jsonb_build_object(
      'buyer_candidate_review_id',r.id
    ) || CASE WHEN relationship_only THEN jsonb_build_object(
      'proposal_kind','relationship_first_contact','outbound_authorized',false,
      'actual_revenue',false) ELSE '{}'::jsonb END;
END;
$function$;


REVOKE ALL ON FUNCTION public.propose_relationship_first_contact(uuid,text,text,text,text,text,timestamptz,jsonb) FROM PUBLIC,empiredb_app,empire_outbound_sender,empire_outbound_approver,empire_sales_director_reviewer,empire_revenue_crm_reader,empire_reply_ingest;
GRANT EXECUTE ON FUNCTION public.propose_relationship_first_contact(uuid,text,text,text,text,text,timestamptz,jsonb) TO empire_relationship_proposer;
COMMENT ON FUNCTION public.propose_relationship_first_contact(uuid,text,text,text,text,text,timestamptz,jsonb) IS 'Tenant-bound relationship-first pending proposal only; no commercial offer, approval, send or raw table permission.';
COMMIT;
