"""Automated source-first missing-site research, SAME Search Fabric service.

Private ODbL candidate memory with UUID-only attempts; no company-field DB
writes, contact export, OSM license claim, separate job or raw web archive.
"""
from __future__ import annotations
from datetime import datetime,timezone,timedelta
from pathlib import Path
from hashlib import sha256
from typing import Callable
import json,uuid,os,fcntl
from empire_os.search_fabric.missing_website_sources_v67 import (
 SCHEMA,INDEX,MAX_SCAN,MAX_SITE_PROBES,index_candidates,match_existing,verify_candidates,
)
from empire_os.search_fabric.source_evidence_store_v61 import atomic_private,immutable_private

SOURCE_NAME='osm_texas_source_candidates_v67.json'
STATE_NAME='missing_website_research_state_v67.json'
REPORT_NAME='missing_website_research_latest_v67.json'
ARCHIVE_NAME='missing_website_archive_v67'
COOLDOWN_DAYS=7

SQL="""SELECT id,business_name,metro,address,phone,niche,website
FROM public.prospects
WHERE nullif(trim(website),'') IS NULL
AND concat_ws(' ',metro,address) ~* '(^|[^A-Za-z])(Texas|TX)($|[^A-Za-z])'
AND (%s::uuid IS NULL OR id>%s::uuid)
ORDER BY id ASC LIMIT %s"""

def missing_site_db_snapshot(dsn:str,*,last_cursor:str|None,limit:int=MAX_SCAN)->list[dict]:
    if not dsn or type(limit) is not int or not 1<=limit<=MAX_SCAN:
        raise ValueError('V67_EXISTING_DB_READ_BOUNDS')
    import psycopg
    with psycopg.connect(dsn,connect_timeout=5) as conn:
        with conn.cursor() as cur:
            cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            cur.execute("SET LOCAL statement_timeout='20000ms'")
            cur.execute('SELECT current_database()')
            if cur.fetchone()[0]!='empiredb':raise ValueError('V67_CANONICAL_EMPIREDB_REQUIRED')
            cur.execute(SQL,(last_cursor,last_cursor,limit))
            rows=[dict(zip(('id','business_name','metro','address','phone','niche','website'),r))
                 for r in cur.fetchall()]
            conn.rollback()
    if len(rows)>limit:raise ValueError('V67_UNTRUSTED_SOURCE_ROW_LIMIT')
    return rows

def initial_state(raw,*,source_sha256:str)->dict:
    if raw is None:
        return {'schema_version':SCHEMA,'cycle':0,'cursor':None,'source_sha256':source_sha256,
                'host_cooldowns':{}}
    if (not isinstance(raw,dict) or raw.get('schema_version')!=SCHEMA
        or raw.get('source_sha256')!=source_sha256 or type(raw.get('cycle')) is not int
        or not 0<=raw['cycle']<=1000000):raise ValueError('V67_SOURCE_STATE_DRIFTED')
    cursor=raw.get('cursor')
    if cursor is not None:uuid.UUID(str(cursor))
    holds=raw.get('host_cooldowns') or {}
    if not isinstance(holds,dict) or len(holds)>5000:raise ValueError('V67_HOST_COOLDOWN_STATE_UNBOUNDED')
    for key,dt in holds.items():
        if len(key)!=64 or not all(ch in '0123456789abcdef' for ch in key):
            raise ValueError('V67_INVALID_HOST_SOURCE_DIGEST')
        if datetime.fromisoformat(dt).tzinfo is None:raise ValueError('V67_INVALID_SOURCE_TIME')
    return raw

def _read(path:Path):
    if path.is_symlink():raise ValueError('V67_PRIVATE_SYMLINK_REFUSED')
    return json.loads(path.read_text()) if path.is_file() else None

def run(*,root:Path,dsn:str,permission_check:Callable,probe:Callable,
        fetch_missing:Callable=missing_site_db_snapshot,now:datetime|None=None,
        max_probes:int=MAX_SITE_PROBES,scan_limit:int=MAX_SCAN)->dict:
    if (type(max_probes) is not int or not 0<=max_probes<=MAX_SITE_PROBES
        or type(scan_limit) is not int or not 1<=scan_limit<=MAX_SCAN
        or root.is_symlink() or not root.is_dir() or root.stat().st_mode&0o077):
        raise ValueError('V67_MISSING_SITE_SOURCE_BOUNDARY')
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None:raise ValueError('V67_TIMEZONE_REQUIRED')
    source_file=root/SOURCE_NAME
    if not source_file.is_file() or source_file.is_symlink() or source_file.stat().st_size>1000000:
        raise ValueError('V67_PRIVATE_ODBL_SOURCE_MISSING')
    source_raw=source_file.read_bytes();source_sha=sha256(source_raw).hexdigest()
    catalog=index_candidates(json.loads(source_raw))
    current=initial_state(_read(root/STATE_NAME),source_sha256=source_sha)
    cycle=current['cycle']+1
    archive=root/ARCHIVE_NAME
    if archive.is_symlink():raise ValueError('V67_ARCHIVE_SYMLINK_REFUSED')
    archive.mkdir(mode=0o700,exist_ok=True)
    os.chmod(archive,0o700)
    target=archive/f'cycle_{cycle:08d}.json'
    # Replay a previously complete cycle after an interrupted state write.
    existing=_read(target)
    if existing is not None:
        if existing.get('cycle')!=cycle or existing.get('source_sha256')!=source_sha:
            raise ValueError('V67_ARCHIVE_REPLAY_SOURCE_DRIFT')
        new_state=existing.get('state')
        if initial_state(new_state,source_sha256=source_sha)['cycle']!=cycle:
            raise ValueError('V67_ARCHIVE_REPLAY_STATE_UNTRUSTED')
        atomic_private(root/STATE_NAME,new_state)
        atomic_private(root/REPORT_NAME,existing['report'])
        return {'status':'V67_ORIGINAL_MISSING_WEBSITE_ARCHIVED_CYCLE_RECOVERED',
                'cycle':cycle,'source_sites_checked':existing['report'].get('site_candidates_checked',0),
                'canonical_prospect_website_updates':0,'source_rights_verified':False}
    last=current.get('cursor')
    rows=fetch_missing(dsn,last_cursor=last,limit=scan_limit)
    wrapped=False
    if not rows and last:
        rows=fetch_missing(dsn,last_cursor=None,limit=scan_limit)
        last=None;wrapped=True
    cutoff=now-timedelta(days=COOLDOWN_DAYS)
    old_cooldowns=current.get('host_cooldowns') or {}
    allowed={key:dt for key,dt in old_cooldowns.items() if datetime.fromisoformat(dt)>=cutoff}
    selected,progress=match_existing(rows,catalog,max_probes=max_probes,
                    excluded_host_digests=frozenset(allowed))
    observations=verify_candidates(selected=selected,permission_check=permission_check,probe=probe)
    for observation in observations:allowed[observation['source_hostname_sha256']]=now.isoformat()
    new_state={'schema_version':SCHEMA,'cycle':cycle,
      'cursor':progress['next_cursor'] if progress['next_cursor'] is not None else last,
      'source_sha256':source_sha,'host_cooldowns':allowed}
    statuses={}
    for o in observations:statuses[o['research_status']]=statuses.get(o['research_status'],0)+1
    report={'schema_version':SCHEMA,
       'mode':'ORIGINAL_SEARCH_FABRIC_AUTOMATED_MISSING_WEBSITE_RESEARCH_HOLD',
       'observed_at_utc':now.isoformat(),
       'source':'GEOFABRIK_TEXAS_OSM_EXTRACT_ODBL_NOT_FOR_RESALE',
       'source_attribution':'© OpenStreetMap contributors',
       'source_license':'Open Database License 1.0',
       'source_license_review_required':True,
       'official_source_business_sites_available':sum(len(x) for x in catalog.values()),
       'existing_missing_website_rows_scanned':len(rows),
       'source_coverage_scope':'TEXAS_EXPLICIT_GEOGRAPHY_ONLY',
       'source_name_geo_candidate_count':len(selected),
       'site_candidates_checked':len(observations),
       'research_status_counts':statuses,
       'name_or_geography_holds':progress['candidate_holds'],
       'source_selection_counts':progress['selection_counts'],
       'observations':observations,
       'wrapped_missing_website_inventory':wrapped,
       'original_prospect_website_updates':0,'original_db_writes':False,
       'independent_company_address_proof_completed':False,
       'new_prospects_created':0,'source_resale_rights_authorized':False,
       'outbound_sent':False}
    immutable_private(target,{'schema_version':SCHEMA,'cycle':cycle,
          'source_sha256':source_sha,'state':new_state,'report':report})
    atomic_private(root/STATE_NAME,new_state)
    atomic_private(root/REPORT_NAME,report)
    return {'status':'ORIGINAL_SEARCH_FABRIC_MISSING_WEBSITE_RESEARCH_CYCLE_COMPLETED',
        'cycle':cycle,'existing_missing_websites_scanned':len(rows),
        'candidate_websites_checked':len(observations),
        'source_name_geo_candidate_count':len(selected),
        'research_status_counts':statuses,
        'held_candidate_reasons':progress['candidate_holds'],
        'private_archive_created':True,'original_prospect_website_updates':0,
        'source_license_or_identity_promoted':False,'new_agent_timer_or_db':0,
        'outbound_sent':False}
