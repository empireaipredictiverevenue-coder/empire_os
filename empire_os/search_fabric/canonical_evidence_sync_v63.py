"""Durable bounded sync of ORIGINAL Search Fabric archives into EmpireDB.

The original 5-minute research cycle must keep working when the separate
canonical review-only INSERT grant/RLS policy is unavailable. Archive-first,
retry-safe and idempotent; it never claims a held record was inserted.
"""
from __future__ import annotations
import json,re
from pathlib import Path
from typing import Callable,Any
from empire_os.search_fabric.source_evidence_store_v61 import _read,atomic_private,ARCHIVE

SCHEMA='empire.search_fabric.canonical_evidence_sync.v63'
CURSOR='canonical_review_sync_v63.json'
MAX_CYCLES=12

def _archive_cycles(root:Path)->list[int]:
    folder=root/ARCHIVE
    if not folder.is_dir() or folder.is_symlink():return []
    names=sorted(folder.glob('cycle_*.json'))
    if len(names)>100000:raise ValueError('V63_ARCHIVE_SET_UNBOUNDED')
    cycles=[]
    for item in names:
        if item.is_symlink() or re.fullmatch(r'cycle_[0-9]{8}\.json',item.name) is None:
            raise ValueError('V63_UNTRUSTED_ARCHIVE_NAME')
        cycles.append(int(item.stem[6:]))
    return sorted(cycles)

def sync(root:Path,*,enabled:bool,append:Callable[[dict],dict]|None,max_cycles:int=MAX_CYCLES)->dict[str,Any]:
    if type(max_cycles) is not int or not 1<=max_cycles<=MAX_CYCLES:
        raise ValueError('V63_BOUNDED_ARCHIVE_REPLAY_REQUIRED')
    archive=_archive_cycles(root)
    path=root/CURSOR
    old=_read(path)
    if old is None:
        # Historical V60 prearchive cycles were never captured. We start
        # from the first actual durable V61 archive, NOT invent old evidence.
        old={'schema_version':SCHEMA,'last_synced_cycle':(archive[0]-1 if archive else 0),
             'last_status':'NOT_YET_ATTEMPTED','successful_insert_count':0}
    if (old.get('schema_version')!=SCHEMA
        or type(old.get('last_synced_cycle')) is not int or old['last_synced_cycle']<0
        or type(old.get('successful_insert_count')) is not int or old['successful_insert_count']<0):
        raise ValueError('V63_ORIGINAL_SYNC_CURSOR_UNTRUSTED')
    last=old['last_synced_cycle']
    if archive and last<archive[0]-1:raise ValueError('V63_SYNC_CURSOR_BEHIND_RETAINED_ARCHIVES')
    expected=last+1
    todo=[n for n in archive if n>=expected]
    if todo and todo[0]!=expected:raise ValueError('V63_MISSING_ARCHIVE_FAIL_CLOSED')
    for left,right in zip(todo,todo[1:]):
        if right!=left+1:raise ValueError('V63_NONCONTIGUOUS_ARCHIVE_FAIL_CLOSED')
    if not enabled or append is None:
        status='CANONICAL_REVIEW_INSERT_DISABLED'
    elif not todo:
        status='CANONICAL_REVIEW_SYNC_CURRENT'
    else:status='CANONICAL_REVIEW_SYNC_PENDING'
    inserted=0; checked=0; reason=None
    if enabled and append is not None:
        for cycle in todo[:max_cycles]:
            record=_read(root/ARCHIVE/f'cycle_{cycle:08d}.json')
            if record is None or record.get('cycle')!=cycle or not isinstance(record.get('report'),dict):
                raise ValueError('V63_ARCHIVED_REPORT_UNTRUSTED')
            try:
                row=append(record['report'])
            except Exception as ex:
                # Only database connectivity/privilege failures may pause
                # synchronisation. Unknown code/evidence errors remain fatal.
                try:import psycopg
                except ImportError:raise
                if not isinstance(ex,psycopg.Error):raise
                reason=type(ex).__name__
                status='CANONICAL_DB_APPEND_HELD_FOR_OPERATOR'
                break
            if not isinstance(row,dict) or type(row.get('observations_appended')) is not int or row['observations_appended']<0:
                raise ValueError('V63_INVALID_CONFIRMED_DATABASE_APPEND_RECEIPT')
            inserted+=row['observations_appended'];checked+=1
            last=cycle
            # Save the prefix after each successful commit. PostgreSQL's
            # deterministic record IDs tolerate replays after a disk crash.
            atomic_private(path,{'schema_version':SCHEMA,'last_synced_cycle':last,
                 'last_status':'CANONICAL_REVIEW_SYNC_IN_PROGRESS',
                 'successful_insert_count':old['successful_insert_count']+inserted})
        if reason is None:
            status=('CANONICAL_REVIEW_SYNC_CURRENT' if checked==len(todo)
                    else 'CANONICAL_REVIEW_SYNC_PARTIAL_BOUNDED')
    latest={'schema_version':SCHEMA,'last_synced_cycle':last,
            'last_status':status,'successful_insert_count':old['successful_insert_count']+inserted}
    if reason:latest['held_db_exception_type']=reason
    atomic_private(path,latest)
    return {'schema_version':SCHEMA,'status':status,
        'review_observations_inserted_this_cycle':inserted,
        'archived_cycles_confirmed_this_cycle':checked,
        'last_canonical_sync_cycle':last,
        'archive_cycles_pending':sum(c>last for c in archive),
        'db_exception_type':reason,
        'original_research_loop_allowed_to_continue':True,
        'company_fields_updated':0,'contact_or_resale_permission_granted':False}
