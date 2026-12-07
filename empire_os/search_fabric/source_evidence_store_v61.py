"""Crash-recoverable private Search Fabric source evidence memory.

Uses existing original runtime JSON, not a second DB. Preserves every
completed cycle's UUID-only evidence receipts before advancing the cursor.
"""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any,Callable
from empire_os.search_fabric.source_evidence_memory_v61 import (
 SCHEMA,reconcile,digest,
)
CATALOG='source_evidence_catalog_v61.json'
ARCHIVE='source_evidence_archive_v61'
MAX_BYTES=32_000_000


def _read(path:Path)->dict[str,Any]|None:
    if path.is_symlink():raise ValueError('V61_SYMLINK_EVIDENCE_DENIED')
    if not path.exists():return None
    if not path.is_file() or path.stat().st_size>MAX_BYTES:
        raise ValueError('V61_UNSAFE_EVIDENCE_STATE')
    raw=json.loads(path.read_text())
    if not isinstance(raw,dict):raise ValueError('V61_UNSAFE_EVIDENCE_STATE')
    return raw


def _body(data:dict)->bytes:
    b=(json.dumps(data,sort_keys=True,separators=(',',':'))+'\n').encode()
    if len(b)>MAX_BYTES:raise ValueError('V61_EVIDENCE_CATALOG_CAP_REACHED')
    return b


def atomic_private(path:Path,data:dict)->None:
    if path.is_symlink() or path.parent.is_symlink() or not path.parent.is_dir():
        raise ValueError('V61_UNSAFE_ATOMIC_PATH')
    temp=path.with_name(path.name+'.v61-staging')
    fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(_body(data));f.flush();os.fsync(f.fileno())
        os.replace(temp,path)
    except BaseException:
        temp.unlink(missing_ok=True);raise


def immutable_private(path:Path,data:dict)->None:
    if path.is_symlink() or path.parent.is_symlink() or not path.parent.is_dir():
        raise ValueError('V61_UNSAFE_ARCHIVE_PATH')
    body=_body(data)
    fd,temp_name=tempfile.mkstemp(
        prefix=f'.{path.name}.',suffix='.tmp',dir=str(path.parent)
    )
    temp=Path(temp_name)
    dir_fd=None
    try:
        handle=os.fdopen(fd,'wb')
        fd=-1
        with handle as f:
            f.write(body)
            f.flush()
            os.fsync(f.fileno())
        dir_fd=os.open(path.parent,os.O_RDONLY|getattr(os,'O_DIRECTORY',0))
        os.link(temp,path)
        temp.unlink()
        os.fsync(dir_fd)
    finally:
        if fd>=0:
            os.close(fd)
        temp.unlink(missing_ok=True)
        if dir_fd is not None:
            os.close(dir_fd)


def _archive(root:Path,cycle:int)->Path:
    folder=root/ARCHIVE
    if folder.is_symlink():raise ValueError('V61_ARCHIVE_SYMLINK_DENIED')
    folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    os.chmod(folder,0o700)
    return folder/f'cycle_{cycle:08d}.json'


def bootstrap(root:Path,state:dict)->dict:
    """Recover latest pre-V61 cycle if V60 had already been running."""
    existing=_read(root/CATALOG)
    if existing is not None:return existing
    old=_read(root/'source_recovery_latest.json')
    n=state.get('cycles',0)
    if type(n) is not int or n<0:raise ValueError('V61_SOURCE_CURSOR_INVALID')
    if n and old and old.get('state_cycle_count')==n:
        base=reconcile(history=None,report=old,cycle=n)
        base['pre_v61_cycles_without_archives']=n-1
    elif n:
        # Historical cycles may have no surviving full receipt; never
        # misrepresent their evidence as reviewed or lose cursor progress.
        base={'schema_version':SCHEMA,'mode':'READ_ONLY_FIRST_PARTY_SEARCH_EVIDENCE_MEMORY',
             'cycles_recorded':n,'distinct_prospects_observed':0,
             'last_cycle_at_utc':None,'prospects':{},'last_cycle_observations':[],
             'pre_v61_cycles_without_archives':n,
             'legal_entity_merges':0,'prospect_data_updates':0,
             'source_rights_or_contact_authorization_assumed':False,
             'buyer_outreach_or_revenue_triggered':False}
    else:
        base={'schema_version':SCHEMA,'mode':'READ_ONLY_FIRST_PARTY_SEARCH_EVIDENCE_MEMORY',
             'cycles_recorded':0,'distinct_prospects_observed':0,
             'last_cycle_at_utc':None,'prospects':{},'last_cycle_observations':[],
             'pre_v61_cycles_without_archives':0,
             'legal_entity_merges':0,'prospect_data_updates':0,
             'source_rights_or_contact_authorization_assumed':False,
             'buyer_outreach_or_revenue_triggered':False}
    atomic_private(root/CATALOG,base)
    return base


def recover(root:Path,current_state:dict,*,on_before_commit:Callable|None=None)->tuple[dict,dict]:
    """Replay only a fully archived cycle not yet committed to V60 state."""
    current_cycle=current_state['cycles']
    path=_archive(root,current_cycle+1)
    if path.is_symlink():
        raise ValueError('V61_SYMLINK_EVIDENCE_DENIED')
    if path.exists():
        if not path.is_file() or path.stat().st_size>MAX_BYTES:
            raise ValueError('V61_UNSAFE_EVIDENCE_STATE')
        try:
            record=json.loads(path.read_text())
        except (json.JSONDecodeError,UnicodeDecodeError):
            raise ValueError('V61_ARCHIVE_EMPTY_OR_CORRUPT') from None
        if not isinstance(record,dict):
            raise ValueError('V61_ARCHIVE_EMPTY_OR_CORRUPT')
    else:
        record=None
    catalog=bootstrap(root,current_state)
    if catalog.get('cycles_recorded',0)<current_cycle:
        raise ValueError('V61_EVIDENCE_CATALOG_BEHIND_COMMITTED_CURSOR')
    if record is None:
        return current_state,catalog
    if record.get('cycle')!=current_cycle+1 or not isinstance(record.get('state'),dict):
        raise ValueError('V61_ARCHIVED_UNCOMMITTED_CYCLE_UNTRUSTED')
    future=record['state'];report=record['report']
    if future.get('cycles')!=current_cycle+1:
        raise ValueError('V61_ARCHIVED_CURSOR_OUT_OF_ORDER')
    if catalog.get('cycles_recorded')==future['cycles']:
        new_catalog=catalog  # Crash after catalog commit, before cursor.
    else:
        new_catalog=reconcile(history=catalog,report=report,cycle=future['cycles'])
    if digest(new_catalog)!=record.get('catalog_sha256'):
        raise ValueError('V61_ARCHIVE_CATALOG_DIGEST_MISMATCH')
    if on_before_commit is not None:
        on_before_commit(report)  # Must be idempotent on archive replay.
    atomic_private(root/CATALOG,new_catalog)
    atomic_private(root/'source_recovery_state_v60.json',future)
    atomic_private(root/'source_recovery_latest.json',report)
    return future,new_catalog


def commit(root:Path,*,catalog:dict,report:dict,next_state:dict,
           on_before_commit:Callable|None=None)->dict:
    next_cycle=next_state.get('cycles')
    if type(next_cycle) is not int or next_cycle!=catalog.get('cycles_recorded')+1:
        raise ValueError('V61_NONMONOTONIC_CYCLE_COMMIT')
    next_catalog=reconcile(history=catalog,report=report,cycle=next_cycle)
    payload={'schema_version':SCHEMA,'cycle':next_cycle,'report':report,
       'state':next_state,'catalog_sha256':digest(next_catalog)}
    immutable_private(_archive(root,next_cycle),payload)
    reviewed=None
    if on_before_commit is not None:
        reviewed=on_before_commit(report)  # DB table must be review-only.
    atomic_private(root/CATALOG,next_catalog)
    atomic_private(root/'source_recovery_state_v60.json',next_state)
    atomic_private(root/'source_recovery_latest.json',report)
    return {'archived_cycle':next_cycle,
        'cumulative_distinct_prospects_observed':next_catalog['distinct_prospects_observed'],
        'cumulative_cycles_recorded':next_catalog['cycles_recorded'],
        'catalog_sha256':digest(next_catalog),
        'canonical_review_evidence_append':reviewed,
        'unverified_evidence_only':True,
        'canonical_db_evidence_rows_appended':(reviewed or {}).get('observations_appended',0),
        'canonical_db_writes':(reviewed or {}).get('observations_appended',0),
        'entity_merges_or_outbound_actions':0}
