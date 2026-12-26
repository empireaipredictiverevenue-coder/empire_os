"""Original EmpireOS autonomous Search Fabric gap→source→verify→remember.

Runs under one dedicated Search Fabric scheduled cycle; original EmpireDB
uses a read-only REPEATABLE READ transaction, then only observed permitted
public website evidence is saved in private runtime JSON. No contact/output
leak to logs, no paid SERP, CRM or entity promotion.
"""
from __future__ import annotations
import argparse,fcntl,hashlib,json,os,subprocess,time
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit
import requests
from urllib import robotparser
from empire_os.search_fabric.site_probe import probe_site,_public_url_allowed,USER_AGENT as PROBE_USER_AGENT
from empire_os.search_fabric.source_evidence_store_v61 import recover as recover_memory,commit as commit_memory
from empire_os.search_fabric.canonical_review_evidence_v62 import append_review_evidence
from empire_os.search_fabric.canonical_evidence_sync_v63 import sync as sync_canonical_archive
from empire_os.search_fabric.review_rls_diagnostic_v64 import diagnose as diagnose_rls
from empire_os.search_fabric.auto_batch_orchestrator_v66 import run_bounded
from empire_os.search_fabric.missing_website_cycle_v67 import run as run_missing_website
from empire_os.search_fabric.geo_opportunity_cycle_v68 import run as run_geo_opportunity
from empire_os.search_fabric.geo_supply_cycle_v69 import run as run_geo_supply
from empire_os.search_fabric.geo_department_owner_packet_v70 import build as build_geo_owner_packet
from empire_os.search_fabric.geo_department_owner_bundle_v71 import build as seal_geo_owner_bundle
from empire_os.search_fabric.automated_source_recovery_v60 import (
 SCHEMA,MAX_SCAN,MAX_VERIFY,AGENT,acceptable_url,source_recovery_cycle,normalize_state,
)

ROOT=Path('/srv/empire_os/runtime/search_fabric_evidence')
STATE=ROOT/'source_recovery_state_v60.json'
LATEST=ROOT/'source_recovery_latest.json'
LOCK=ROOT/'source_recovery_v60.lock'

QUERY='''WITH a AS MATERIALIZED (
 SELECT DISTINCT prospect_id FROM public.prospect_acquisitions
), l AS MATERIALIZED (
 SELECT DISTINCT prospect_id FROM public.prospect_entity_links WHERE active IS TRUE
), q AS MATERIALIZED (
 SELECT DISTINCT prospect_id FROM public.prospect_qualifications
 WHERE scoring_engine='empire_os.lead_scoring' AND scoring_version='v2'
)
SELECT p.id,p.business_name,p.website,p.phone,p.niche,
       (a.prospect_id IS NOT NULL) has_acquisition,
       (l.prospect_id IS NOT NULL) has_entity_link,
       (q.prospect_id IS NOT NULL) v2_scored
FROM public.prospects p
LEFT JOIN a ON a.prospect_id=p.id
LEFT JOIN l ON l.prospect_id=p.id
LEFT JOIN q ON q.prospect_id=p.id
WHERE (%s::uuid IS NULL OR p.id > %s::uuid)
ORDER BY p.id ASC
LIMIT %s'''

CENSUS='''SELECT (SELECT count(*)::bigint FROM public.prospects),
(SELECT count(*)::bigint FROM public.enriched_leads),
(SELECT count(*)::bigint FROM public.prospects WHERE nullif(trim(website),'') IS NULL),
(SELECT count(*)::bigint FROM public.prospects WHERE nullif(trim(niche),'') IS NULL),
(SELECT count(*)::bigint FROM public.prospects WHERE nullif(trim(phone),'') IS NULL)'''

def db_snapshot(last_cursor:str|None,*,limit:int)->tuple[list[dict],dict]:
    import psycopg
    dsn=os.environ.get('EMPIREDB_DSN')
    if not dsn:raise ValueError('ORIGINAL_CANONICAL_EMPIREDB_ENV_MISSING')
    with psycopg.connect(dsn,connect_timeout=5) as conn:
      with conn.cursor() as cursor:
        cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        cursor.execute("SET LOCAL statement_timeout='25000ms'")
        cursor.execute('SELECT current_database()')
        if cursor.fetchone()[0]!='empiredb':raise ValueError('ORIGINAL_CANONICAL_DATABASE_REQUIRED')
        cursor.execute(QUERY,(last_cursor,last_cursor,limit))
        rows=[{'id':str(r[0]),'business_name':r[1],'website':r[2],
              'phone':r[3],'niche':r[4],
              'has_acquisition':r[5],'has_entity_link':r[6],
              'v2_scored':r[7]} for r in cursor.fetchall()]
        cursor.execute(CENSUS)
        total,leads,missing_web,missing_niche,missing_phone=map(int,cursor.fetchone())
        conn.rollback()
    if total<1 or leads<0 or len(rows)>limit:
        raise ValueError('ORIGINAL_SEARCH_FABRIC_DATABASE_POPULATION_UNTRUSTED')
    return rows,{'original_existing_prospects':total,'original_canonical_enriched_leads_separate':leads,
       'existing_prospect_missing_website_field':missing_web,
       'existing_prospect_missing_niche_field':missing_niche,
       'existing_prospect_missing_phone_field':missing_phone}


def robots_permits(url:str,*,get=requests.get)->bool:
    """Robots check on the same public origin, conservative on errors."""
    origin=acceptable_url(url)
    if not origin or not _public_url_allowed(origin):return False
    u=urlsplit(origin)
    robots=f'{u.scheme}://{u.netloc}/robots.txt'
    if not _public_url_allowed(robots):return False
    try:
        response=get(robots,timeout=3.5,headers={'User-Agent':PROBE_USER_AGENT,
            'Accept':'text/plain'},allow_redirects=False)
        if response.status_code in (404,410):return True
        if response.status_code!=200:return False
        if len(response.content)>100_000:return False
        parser=robotparser.RobotFileParser()
        parser.parse(response.text.splitlines())
        # Authorise the requested path, not just the origin homepage.
        return bool(parser.can_fetch(PROBE_USER_AGENT,url))
    except requests.RequestException:return False


def atomic_save(path:Path,data:dict)->None:
    if path.is_symlink() or not path.parent.is_dir() or path.parent.is_symlink():
        raise ValueError('UNSAFE_SOURCE_EVIDENCE_OUTPUT_LOCATION')
    body=(json.dumps(data,sort_keys=True,indent=2)+'\n').encode()
    if len(body)>2_000_000:raise ValueError('SOURCE_RECOVERY_RESULT_TOO_LARGE')
    temp=path.with_name(path.name+'.staged')
    fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'wb') as out:
            out.write(body);out.flush();os.fsync(out.fileno())
        os.replace(temp,path)
    except BaseException:
        temp.unlink(missing_ok=True);raise


def run(*,limit:int=MAX_SCAN,max_verify:int=MAX_VERIFY,web_enabled:bool=True,now:datetime|None=None,time_budget_seconds:float=100)->dict:
    if (type(limit) is not int or not 1<=limit<=MAX_SCAN or type(max_verify) is not int
        or not 0<=max_verify<=MAX_VERIFY or not isinstance(web_enabled,bool)):
        raise ValueError('SEARCH_FABRIC_V60_UNBOUNDED_RUN_ARGUMENTS')
    if ROOT.is_symlink():raise ValueError('SEARCH_FABRIC_RUNTIME_SYMLINK_REJECTED')
    ROOT.mkdir(parents=True,exist_ok=True,mode=0o700)
    os.chmod(ROOT,0o700)
    fd=os.open(LOCK,os.O_RDWR|os.O_CREAT,0o600)
    with os.fdopen(fd,'r+') as lock:
        try:fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return {'status':'ORIGINAL_SEARCH_FABRIC_CYCLE_ALREADY_RUNNING','new_prospects_created':0}
        current=normalize_state(json.loads(STATE.read_text()) if STATE.exists() else None)
        db_append_enabled=os.environ.get('EMPIRE_SEARCH_FABRIC_V62_REVIEW_APPEND')=='enabled'
        append_fn=(lambda source:append_review_evidence(
            report=source,dsn=os.environ.get('EMPIREDB_DSN',''))) if db_append_enabled else None
        current,catalog=recover_memory(ROOT,current)
        cursor=current['next_cursor']
        rows,census=db_snapshot(cursor,limit=limit)
        wrapped=False
        if not rows and cursor:
            rows,census=db_snapshot(None,limit=limit)
            current['next_cursor']=None
            wrapped=True
        date=now or datetime.now(timezone.utc)
        # An explicitly disabled web mode still measures source gaps and
        # advances only the read-only scan cursor. No test traffic is sent.
        result,new_state=source_recovery_cycle(rows=rows,state=current,now=date,
            max_verify=max_verify if web_enabled else 0,
            probe=probe_site,permission_check=robots_permits,
            time_budget_seconds=time_budget_seconds)
        result['original_database_census']=census
        result['scanned_to_end_and_wrapped']=wrapped
        result['source_rights_check_enabled']=web_enabled
        result['source_policy']='ROBOTS_ALLOW_AND_PUBLIC_FIRST_PARTY_ONLY'
        result['source_selection_not_automatic_CRM_promotion']=True
        result['original_qualified_prospects_untouched']=True
        result['new_search_api_requests']=0
        # Append immutable source evidence first; then atomically promote
        # review-only memory and ORIGINAL V60 cursor. On a crash the archive
        # is replayable, so a complete site review cannot disappear.
        memory=commit_memory(ROOT,catalog=catalog,report=result,next_state=new_state)
        canonical_sync=sync_canonical_archive(ROOT,enabled=db_append_enabled,append=append_fn)
        if canonical_sync.get('db_exception_type')=='InsufficientPrivilege':
            canonical_sync['db_policy_diagnostic']=diagnose_rls(os.environ.get('EMPIREDB_DSN',''))
        return {'status':'ORIGINAL_SEARCH_FABRIC_AUTONOMOUS_EVIDENCE_CYCLE_COMPLETED',
          'observed_at_utc':result['observed_at_utc'],
          'source_scan_count':result['scanned_existing_prospect_rows'],
          'first_party_sites_attempted':result['official_sites_attempted'],
          'source_selection_counts':result['source_selection_counts'],
          'permission_checks_attempted':result['permission_checks_attempted'],
          'website_probes_attempted':result['website_probes_attempted'],
          'website_probe_ok_reports':result['website_probe_ok_reports'],
          'research_status_counts':result['research_status_counts'],
          'original_database_census':census,
          'state_cycle_count':new_state['cycles'],
          'durable_search_fabric_evidence_memory':memory,
          'canonical_review_evidence_sync':canonical_sync,
          'source_recovery_runtime_report_sha256':hashlib.sha256(LATEST.read_bytes()).hexdigest(),
          'database_writes':bool(canonical_sync.get('review_observations_inserted_this_cycle',0)),
          'canonical_review_evidence_rows_appended':canonical_sync.get('review_observations_inserted_this_cycle',0),
          'original_company_fields_modified':False,
          'outreach_sent':False,'new_leads_created':False}


def main()->None:
    p=argparse.ArgumentParser()
    p.add_argument('--read-only-cycle',action='store_true',required=True)
    p.add_argument('--scan-limit',type=int,default=400)
    p.add_argument('--verify-limit',type=int,default=12)
    p.add_argument('--no-web',action='store_true')
    args=p.parse_args()
    service_started=time.monotonic()
    finished=run_bounded(run_one=run,scan_limit=args.scan_limit,
                         verify_limit=args.verify_limit,web_enabled=not args.no_web)
    # Preserve the EXISTING Search Fabric DB reader. This is one bounded,
    # one-time duplicate-count check of four pinned first-party research sites.
    # It does not grant tenant CRM clearance, buyer status or contact rights.
    from scripts.original_canonical_overture_domain_check_20261110 import run_once as check_overture_domains
    finished["original_overture_prospect_domain_readonly_check"] = check_overture_domains()
    # One exact-source company alias check in the SAME protected original
    # service reader: aggregate existing phone/name/alternate domains only.
    # Never grant tenant identity, buyer or contact permission.
    from scripts.original_overture_account_alias_review_20261111 import run_once as review_overture_aliases
    finished["original_overture_account_alias_readonly_review"] = review_overture_aliases()
    # One bounded Overture geo batch per UTC day through the ORIGINAL
    # Search Fabric service, inside its existing protected write directory.
    # No user/CRM authority, contacts or new service. Hold on budget expiry.
    if not args.no_web and finished.get("elapsed_seconds",180)<=85:
        from scripts.owner_overture_daily_research_20261111 import run_daily as run_overture_daily
        finished["original_overture_daily_licensed_research"]=run_overture_daily()
    else:
        finished["original_overture_daily_licensed_research"]={
            "status":"ORIGINAL_SEARCH_FABRIC_BUDGET_OR_WEB_SOURCE_HOLD",
            "research_sources":0,"database_writes":False,
            "outbound_sent":False,
        }
    # Source-first offline website recovery uses the SAME original timer and
    # original EmpireDB reader, only when the bounded V66 cycle left adequate
    # wall time before the existing 240-second service timeout.
    if not args.no_web and finished.get('elapsed_seconds',180)<=140:
        finished['missing_website_source_research']=run_missing_website(
            root=ROOT,dsn=os.environ.get('EMPIREDB_DSN',''),
            permission_check=robots_permits,probe=probe_site)
    else:
        finished['missing_website_source_research']={
            'status':'V67_EXISTING_TIMER_BUDGET_OR_WEB_POLICY_HOLD',
            'candidate_websites_checked':0,'original_prospect_website_updates':0}
    # Reuse original 5-minute Search Fabric execution and original existing
    # Storm/Opportunity truth boundaries. No separate storm service created.
    if not args.no_web and finished.get('elapsed_seconds',180)<=140:
        finished['geo_opportunity_source_research']=run_geo_opportunity(root=ROOT)
    else:
        finished['geo_opportunity_source_research']={
            'status':'V68_ORIGINAL_SERVICE_BUDGET_OR_NETWORK_POLICY_HOLD',
            'new_research_handoff_briefs':0,
            'property_damage_or_verified_buyer_intent_inferred':False}
    # Source-backed geo opportunity versus actual original company supply:
    # separate read-only aggregate queries, never company/CRM mutations.
    if (not args.no_web and finished.get('elapsed_seconds',180)<=140
        and os.environ.get('EMPIREDB_DSN')
        and finished['geo_opportunity_source_research'].get('status')==
            'ORIGINAL_GEO_OPPORTUNITY_SOURCE_CYCLE_COMPLETED'):
        finished['geo_market_supply_intelligence']=run_geo_supply(
            root=ROOT,dsn=os.environ.get('EMPIREDB_DSN',''))
    else:
        finished['geo_market_supply_intelligence']={
            'status':'V69_ORIGINAL_SOURCE_BUDGET_OR_FEED_HOLD',
            'supply_research_briefs':0,'actual_leads_created':0,
            'outreach_sent':False}
    # V70: prepare only a hash-pinned source packet in THIS service's private
    # evidence directory. The original department worker owns dispatch,
    # claims and completion; no work queue is touched by this scheduled job.
    try:
        finished['geo_department_owner_packet']=build_geo_owner_packet(root=ROOT)
    except (ValueError,OSError,KeyError,TypeError,json.JSONDecodeError) as exc:
        finished['geo_department_owner_packet']={
            'status':'V70_GEO_SOURCE_PACKET_HELD',
            'error_class':type(exc).__name__,
            'department_review_completed_verified':False,
            'new_queue_items_created':0,'outbound_sent':False}
    # Seal one immutable, private evidence snapshot per UTC hour so that
    # the original worker can later verify precisely what was offered.
    # Source-side only: no department queue, receipt claim or commercial write.
    try:
        finished['geo_department_immutable_bundle']=seal_geo_owner_bundle(root=ROOT)
    except (ValueError,OSError,KeyError,TypeError,json.JSONDecodeError) as exc:
        finished['geo_department_immutable_bundle']={
            'status':'V71_GEO_BUNDLE_SEAL_HELD',
            'error_class':type(exc).__name__,
            'worker_review_verified':False,'new_queue_items_created':0,
            'outbound_sent':False,'revenue_verified':False}
    # Existing Search Fabric cycle: private, non-authoritative research handoff.
    # Fail closed on missing receipts; never block the source worker or promote CRM.
    try:
        from empire_os.search_fabric.revenue_evidence_bridge import reconcile
        buyer=json.loads((Path('/srv/empire_os/runtime/buyer_acquisition/review_readiness_latest.json')).read_text())
        revenue=json.loads((Path('/srv/empire_os/runtime/revenue_pulse/latest.json')).read_text())
        search=json.loads(LATEST.read_text())
        bridge=reconcile(search,buyer,revenue)
        atomic_save(ROOT/'predictive_revenue_evidence_bridge_latest.json',bridge)
        finished['predictive_revenue_evidence_bridge']={
            'status':'RESEARCH_ONLY_HANDOFF_WRITTEN',
            'feature_admission':bridge['predictive_cloud_feature_admission'],
            'crm_promotion':False,'recognized_revenue_inferred':False}
    except (OSError,ValueError,TypeError,KeyError,json.JSONDecodeError) as exc:
        finished['predictive_revenue_evidence_bridge']={
            'status':'HELD_MISSING_OR_INVALID_SOURCE_RECEIPT',
            'error_class':type(exc).__name__,
            'crm_promotion':False,'recognized_revenue_inferred':False}
    # Existing five-minute source cycle: independent count-only outcome audit.
    # Opt-out linkage is suppression evidence, never a signed commercial win.
    try:
        from empire_os.predictive_cloud_outcome_evidence_audit import count_only_audit
        runtime=Path('/srv/empire_os/runtime')
        sources={
            'consent':'consent_suppression/outcome_linkage_latest.json',
            'campaign':'campaigns_control/campaign_measured_outcome_latest.json',
            'pulse':'revenue_pulse/latest.json',
            'intelligence':'predictive_intelligence/latest.json',
        }
        inputs={}
        for name,relative in sources.items():
            original=runtime/relative
            if original.is_symlink() or original.stat().st_size>2_000_000:
                raise ValueError('OUTCOME_AUDIT_UNTRUSTED_SOURCE_LOCATION')
            inputs[name]=json.loads(original.read_text())
        audit=count_only_audit(**inputs,now=datetime.now(timezone.utc))
        atomic_save(ROOT/'predictive_cloud_outcome_audit_latest.json',audit)
        finished['predictive_cloud_outcome_audit']={
            'status':'COUNT_ONLY_AUDIT_WRITTEN',
            'signed_tenant_admission':False,
            'eligible_forecast_training_samples':0,
            'suppression_opt_out_links':audit['suppression_opt_out_links'],
            'campaign_exact_matches':audit['campaign_exact_outcome_matches_observed']}
    except (OSError,ValueError,TypeError,KeyError,json.JSONDecodeError) as exc:
        finished['predictive_cloud_outcome_audit']={
            'status':'HELD_MISSING_OR_UNTRUSTED_CANONICAL_SOURCE',
            'error_class':type(exc).__name__,
            'signed_tenant_admission':False,'eligible_forecast_training_samples':0}
    # SEC_FORM_D_V1_EXISTING_SEARCH_FABRIC_OWNER_RELEASE_20261117
    # Official US federal daily index, bounded once per six hours.
    # Original Search Fabric timer owns execution; this is a private,
    # observational source, not a customer dataset or verified startup feed.
    if not args.no_web and finished.get("elapsed_seconds", 180) <= 140:
        try:
            from empire_os.search_fabric.sec_formd_source_quality_v1 import review_once as review_sec_form_d
            finished["sec_formd_source_intelligence"] = review_sec_form_d(root=ROOT)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            finished["sec_formd_source_intelligence"] = {
                "status": "SEC_FORMD_SOURCE_EVIDENCE_HOLD",
                "error_class": type(exc).__name__,
                "new_filing_records": 0,
                "network_requests_unverified": True,
                "tenant_db_writes": False,
                "commercial_release": False,
            }
    else:
        finished["sec_formd_source_intelligence"] = {
            "status": "SEC_FORMD_ORIGINAL_OWNER_NO_WEB_OR_TIME_BUDGET_HOLD",
            "new_filing_records": 0,
            "network_requests": 0,
            "tenant_db_writes": False,
            "commercial_release": False,
        }
    # Existing Search Fabric owner, same protected canonical read-only role.
    # One bounded 12-case observation per UTC day; not a CRM/identity write.
    try:
        from scripts.original_canonical_identity_readonly_owner_hook_20261118 import run_once as review_canonical_identity
        finished['original_canonical_identity_review'] = review_canonical_identity(
            root=Path('/srv/empire_os'),source_dir=ROOT,
            dsn=os.environ.get('EMPIREDB_DSN',''))
    except Exception as exc:
        # Never let an optional evidence reader disrupt original collection.
        finished['original_canonical_identity_review'] = {
            'status':'CANONICAL_IDENTITY_SOURCE_OR_DB_INTEGRITY_HOLD',
            'error_class':type(exc).__name__,
            'read_only_join_verified':False,
            'canonical_identity_links_created':0,
            'outbound_sent':False}
    # Same original Search Fabric protected EmpireDB reader and owned timer.
    # Once-daily official licence cache evidence review: no contacts, no links.
    try:
        from scripts.review_original_canonical_identity_official_cache_20261118 import run_once as review_official_identity
        finished['original_canonical_official_cache_review']=review_official_identity(
            root=Path('/srv/empire_os'),dsn=os.environ.get('EMPIREDB_DSN',''))
    except (ValueError,OSError,TypeError,KeyError,json.JSONDecodeError) as exc:
        finished['original_canonical_official_cache_review']={
            'status':'ORIGINAL_OFFICIAL_CACHE_SOURCE_OR_IDENTITY_INTEGRITY_HOLD',
            'error_class':type(exc).__name__,
            'official_legal_entity_verified':False,
            'canonical_links_created':0,
            'new_external_requests':0}
    # Existing Search Fabric original owner: read-only official registry
    # route for already selected source UUIDs; no network/DB query or link.
    try:
        from hashlib import sha256 as _market_sha256
        _market_helper=Path('/srv/empire_os/scripts/read_original_canonical_market_registry_route_20261118.py')
        if _market_sha256(_market_helper.read_bytes()).hexdigest()!='a57f25621c0b70b1dc47480b62986b742134f6d319972bf06e29fb637390d84c':
            raise ValueError('ORIGINAL_MARKET_REGISTRY_SOURCE_PIN_DRIFT_HOLD')
        from scripts.read_original_canonical_market_registry_route_20261118 import run_once as review_market_registry
        finished['original_canonical_market_registry_route']=review_market_registry(
            root=Path('/srv/empire_os'))
    except Exception as exc:
        finished['original_canonical_market_registry_route']={
            'status':'ORIGINAL_CANONICAL_MARKET_REGISTRY_INTEGRITY_HOLD',
            'error_class':type(exc).__name__,
            'canonical_entity_links_created':0,'new_db_queries':0,
            'new_provider_requests':0}
    # Original Source Reliability Agent: one official catalogue check per day.
    # No additional timer, no paid calls, no permit record or claim promotion.
    if not args.no_web and time.monotonic()-service_started<=190:
        try:
            from empire_os.source_reliability_agent import run_wichita_catalogue_recovery
            finished['source_agent_wichita_catalogue']=run_wichita_catalogue_recovery(root=ROOT)
        except (OSError,ValueError,TypeError,KeyError) as exc:
            finished['source_agent_wichita_catalogue']={'status':'CATALOGUE_RECOVERY_HELD','error_class':type(exc).__name__}
    print(json.dumps(finished,sort_keys=True))

if __name__=='__main__':main()
