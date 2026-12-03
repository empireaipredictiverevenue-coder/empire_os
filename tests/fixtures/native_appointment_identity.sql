-- Minimal disposable fixture for the existing CRM identity contract.
CREATE TABLE public.prospects (id uuid PRIMARY KEY);
CREATE TABLE public.business_entities (id uuid PRIMARY KEY);
CREATE TABLE public.prospect_entity_links (prospect_id uuid UNIQUE NOT NULL REFERENCES public.prospects(id), entity_id uuid NOT NULL REFERENCES public.business_entities(id), active boolean NOT NULL DEFAULT true);
CREATE TABLE public.tenant_business_entity_bindings (tenant_id uuid NOT NULL, entity_id uuid NOT NULL REFERENCES public.business_entities(id), active boolean NOT NULL DEFAULT true, valid_from timestamptz NOT NULL DEFAULT now(), valid_until timestamptz, PRIMARY KEY (tenant_id,entity_id));

-- Isolated analogue of migration 018's session_user lookup, not production authority.
CREATE TABLE public.test_tenant_logins (role_name name PRIMARY KEY, tenant_id uuid, active boolean NOT NULL DEFAULT true);
INSERT INTO public.test_tenant_logins VALUES ('calnode_test','00000000-0000-0000-0000-000000000001',true), ('calnode_tenant_a','00000000-0000-0000-0000-000000000001',true), ('calnode_tenant_b','00000000-0000-0000-0000-000000000005',true);
CREATE FUNCTION public.empire_current_tenant_id() RETURNS uuid LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public AS $$ SELECT tenant_id FROM public.test_tenant_logins WHERE role_name=session_user AND active $$;
REVOKE ALL ON FUNCTION public.empire_current_tenant_id() FROM PUBLIC;
CREATE ROLE calnode_tenant_a LOGIN;
CREATE ROLE calnode_tenant_b LOGIN;
-- Synthetic owner records, only for the disposable test cluster.
CREATE TABLE public.test_scheduling_authority (tenant uuid, prospect uuid, appointment uuid, host text, slug text, starts timestamptz, ends timestamptz, evidence text, expires timestamptz, revoked boolean DEFAULT false, calendar_allowed boolean DEFAULT true, purpose text DEFAULT 'schedule_appointment');
CREATE FUNCTION public.owner_scheduling_authorized(t uuid,p uuid,a uuid,h text,s text,st timestamptz,en timestamptz,e text) RETURNS boolean LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,public AS $$
 SELECT EXISTS (SELECT 1 FROM public.test_scheduling_authority x WHERE (x.tenant,x.prospect,x.appointment,x.host,x.slug,x.starts,x.ends,x.evidence)=(t,p,a,h,s,st,en,e) AND x.expires>clock_timestamp() AND NOT x.revoked AND x.calendar_allowed AND x.purpose='schedule_appointment') $$;
REVOKE ALL ON FUNCTION public.owner_scheduling_authorized(uuid,uuid,uuid,text,text,timestamptz,timestamptz,text) FROM PUBLIC;
