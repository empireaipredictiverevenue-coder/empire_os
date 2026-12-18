"""Autonomous public geographic-source cycle inside ORIGINAL Search Fabric.

One bounded NWS public read in the existing 5-minute service. No second storm
agent, geospatial database, paid imagery or contact/lead acquisition authority.
"""
from __future__ import annotations
from datetime import datetime,timezone,timedelta
from hashlib import sha256
from pathlib import Path
import json,os,urllib.request,urllib.error
from typing import Any,Callable
from empire_os.search_fabric.geo_opportunity_v68 import (
 SOURCE,SCHEMA,normalize_active,ranked_research_briefs,
)
from empire_os.search_fabric.source_evidence_store_v61 import atomic_private,immutable_private

STATE='geo_opportunity_state_v68.json'
LATEST='geo_opportunity_latest_v68.json'
HANDOFF='geo_opportunity_research_handoff_v68.json'
ARCHIVE='geo_opportunity_archive_v68'
MAX_RESPONSE_BYTES=2_500_000
from empire_os.source_reliability_agent import read_supervised_nws_response, public_source_recovery_decision


def fetch_official_alerts(*,urlopen=urllib.request.urlopen)->dict:
    req=urllib.request.Request(SOURCE,headers={
      'User-Agent':'Empire-AI-Search-Fabric/1.0 (+https://empire-ai.co.uk)',
      'Accept':'application/geo+json',
      'Cache-Control':'no-cache'},method='GET')
    with urlopen(req,timeout=10) as response:
        if getattr(response,'status',200)!=200:
            raise ValueError('V68_NWS_SOURCE_HTTP_UNAVAILABLE')
        if str(response.headers.get('Content-Type') or '').split(';',1)[0] not in ('application/geo+json','application/json'):
            raise ValueError('V68_NWS_SOURCE_CONTENT_TYPE_INVALID')
        body,decision=read_supervised_nws_response(response,initial_limit=MAX_RESPONSE_BYTES)
    payload=json.loads(body.decode('utf-8'))
    if not isinstance(payload,dict):raise ValueError('V68_OFFICIAL_NWS_FEATURE_COLLECTION_REQUIRED')
    # Internal transport metadata is replaced, never trusted from the remote body.
    payload['_source_agent_transport']={**decision,'response_bytes':len(body),
        'response_sha256':sha256(body).hexdigest(),'single_http_request':True}
    return payload


def _read(path:Path)->dict|None:
    if path.is_symlink():raise ValueError('V68_PRIVATE_SOURCE_SYMLINK_FORBIDDEN')
    if not path.exists():return None
    if not path.is_file() or path.stat().st_size>4_000_000:raise ValueError('V68_SOURCE_STATE_UNTRUSTED')
    value=json.loads(path.read_text())
    if not isinstance(value,dict):raise ValueError('V68_SOURCE_STATE_UNTRUSTED')
    return value


def check_state(raw:dict|None)->dict:
    if raw is None:return {'schema_version':SCHEMA,'cycle':0,'active_geo_event_ids':[],
       'latest_successful_source_retrieval':None,'briefed_geo_event_ids':[]}
    if raw.get('schema_version')!=SCHEMA or type(raw.get('cycle')) is not int or raw['cycle']<0:
        raise ValueError('V68_ORIGINAL_GEO_STATE_DRIFT')
    ids=raw.get('active_geo_event_ids')
    if (not isinstance(ids,list) or len(ids)>250 or any(not isinstance(v,str) or len(v)>120 for v in ids)):
        raise ValueError('V68_GEO_EVENT_STATE_UNBOUNDED')
    briefed=raw.get('briefed_geo_event_ids',[])
    if not isinstance(briefed,list) or len(briefed)>250 or any(not isinstance(v,str) or len(v)>120 for v in briefed):
        raise ValueError('V68_GEO_BRIEF_DELIVERY_CURSOR_UNTRUSTED')
    return raw


def run(*,root:Path,fetch:Callable[[],dict]=fetch_official_alerts,
        now:datetime|None=None)->dict[str,Any]:
    if root.is_symlink() or not root.is_dir() or root.stat().st_mode&0o077:
        raise ValueError('V68_ORIGINAL_SEARCH_EVIDENCE_DIRECTORY_NOT_PRIVATE')
    when=now or datetime.now(timezone.utc)
    if when.tzinfo is None:raise ValueError('V68_GEO_UTC_TIMESTAMP_REQUIRED')
    current=check_state(_read(root/STATE))
    cycle=current['cycle']+1
    archive=root/ARCHIVE
    if archive.is_symlink():raise ValueError('V68_ARCHIVE_SYMLINK_UNTRUSTED')
    archive.mkdir(mode=0o700,parents=False,exist_ok=True)
    os.chmod(archive,0o700)
    target=archive/f'cycle_{cycle:08d}.json'
    older=_read(target)
    if older:
        if older.get('cycle')!=cycle or older.get('schema_version')!=SCHEMA:
            raise ValueError('V68_EXISTING_ARCHIVE_CONFLICT')
        next_state=check_state(older['state'])
        if next_state['cycle']!=cycle:raise ValueError('V68_ARCHIVE_REPLAY_INVALID')
        atomic_private(root/LATEST,older['report'])
        atomic_private(root/HANDOFF,older['handoff'])
        atomic_private(root/STATE,next_state)
        return {'status':'ORIGINAL_GEO_RESEARCH_ARCHIVE_RECOVERED','cycle':cycle,
            'market_briefs_created':older['handoff'].get('candidate_count',0),
            'new_service_or_db':0,'outreach_sent':False}
    try:
        source=fetch()
        snapshot=normalize_active(source,now=when)
    except (urllib.error.URLError,TimeoutError,ValueError,json.JSONDecodeError,OSError) as exc:
        # A transient public feed outage never becomes an empty source event
        # list or an invented event expiry. Preserve last good state intact.
        report={'schema_version':SCHEMA,'mode':'ORIGINAL_GEO_SOURCE_TEMPORARILY_UNAVAILABLE',
            'observed_at_utc':when.isoformat(), 'source':SOURCE,
            'error_class':type(exc).__name__,
            'source_agent_decision':public_source_recovery_decision(source_id='noaa_nws_active_alerts',
                failure=('http_403' if isinstance(exc,urllib.error.HTTPError) and exc.code==403 else
                         'http_429' if isinstance(exc,urllib.error.HTTPError) and exc.code==429 else
                         'hard_cap_exceeded' if str(exc)=='V68_NWS_ALERT_RESPONSE_TOO_LARGE' else
                         'timeout' if isinstance(exc,TimeoutError) else 'invalid_payload' if isinstance(exc,ValueError) else 'unknown')),
            'last_successful_source_retrieval':current['latest_successful_source_retrieval'],
            'market_briefs_created':0,'source_records_inferred':0,
            'source_research_state_modified':False,'outbound_sent':False}
        atomic_private(root/'geo_opportunity_source_status_v68.json',report)
        return {'status':'ORIGINAL_GEO_SOURCE_UNAVAILABLE_RETAIN_PREVIOUS',
            'source_error_class':type(exc).__name__,'market_briefs_created':0,
            'prior_evidence_preserved':True,'outbound_sent':False}
    transport=source.get('_source_agent_transport')
    if fetch is fetch_official_alerts and isinstance(transport,dict):
        snapshot['source_agent_transport']=transport
    previous=set(current['active_geo_event_ids'])
    ids={f"{r['source_event_sha256']}:{r['state']}" for r in snapshot['geo_events']}
    prior_briefed=set(current.get('briefed_geo_event_ids',[]))&ids
    handoff=ranked_research_briefs(snapshot,previous_ids=prior_briefed)
    delivered_ids={b['geo_event_id'] for b in handoff['candidate_briefs']}
    briefed=(prior_briefed | delivered_ids) & ids
    handoff['new_geo_event_count'] = len(ids-previous)
    handoff['handoff_briefs_pending_next_cycle'] = len(ids-briefed)
    handoff['prior_geo_events_no_longer_active'] = len(previous-ids)
    handoff['opportunity_state']='RESEARCH_ONLY_NOT_BUYER_READY'
    next_state={'schema_version':SCHEMA,'cycle':cycle,
        'active_geo_event_ids':sorted(ids),
        'briefed_geo_event_ids':sorted(briefed),
        'latest_successful_source_retrieval':snapshot['retrieved_at_utc']}
    immutable_private(target,{'schema_version':SCHEMA,'cycle':cycle,
         'state':next_state,'report':snapshot,'handoff':handoff})
    atomic_private(root/LATEST,snapshot)
    atomic_private(root/HANDOFF,handoff)
    atomic_private(root/STATE,next_state)
    atomic_private(root/'geo_opportunity_source_status_v68.json',{
        'schema_version':SCHEMA,'mode':'ORIGINAL_GEO_SOURCE_RETRIEVAL_VERIFIED',
        'observed_at_utc':when.isoformat(),'source':SOURCE,
        'last_successful_source_retrieval':snapshot['retrieved_at_utc'],
        'source_records_returned':snapshot['source_records_returned'],
        'source_agent_decision':snapshot.get('source_agent_transport',public_source_recovery_decision(failure='success',source_id='noaa_nws_active_alerts')),
        'outbound_sent':False})
    return {'status':'ORIGINAL_GEO_OPPORTUNITY_SOURCE_CYCLE_COMPLETED',
       'cycle':cycle,'official_nws_features_checked':snapshot['source_records_returned'],
       'current_relevant_source_events':snapshot['eligible_source_events'],
       'state_event_observations':snapshot['research_only_geo_events'],
       'geographic_event_coverage_states':len(snapshot['area_market_counts']),
       'new_geo_events_vs_previous_cycle':handoff['new_geo_event_count'],
       'new_research_handoff_briefs':handoff['candidate_count'],
       'source_backed_handoffs_queued_next_cycle':handoff['handoff_briefs_pending_next_cycle'],
       'expired_or_removed_geo_events':handoff['prior_geo_events_no_longer_active'],
       'source_warnings':snapshot['source_warnings'],
       'new_services_crms_or_databases':0,
       'property_damage_or_verified_buyer_intent_inferred':False,
       'outbound_sent':False,'marketing_published':False,
       'automatic_payment_or_revenue_claim':False}
