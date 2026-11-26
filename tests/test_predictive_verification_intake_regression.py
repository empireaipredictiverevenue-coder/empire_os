import json
from dataclasses import asdict
from pathlib import Path
import pytest
from empire_os import swarm_v6 as swarm
from empire_os.coder import EmpireCoder
from empire_os.coder.jobs import LocalJobQueue, JobKind, JobQueueError
from empire_os.predictive_coding_team import predictive_cloud_coding_team_requests

def fixture(tmp_path):
    root=tmp_path/'repo'
    (root/'runtime').mkdir(parents=True)
    (root/'.git').mkdir()
    (root/'docs').mkdir()
    (root/'docs/BLUEPRINT_V6.md').write_text('# Blueprint\n')
    (root/'empire_os').mkdir()
    specs={r.request_id:r for r in predictive_cloud_coding_team_requests()}
    for spec in specs.values():
        for rel in spec.required_tests:
            p=root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('def test_ok():\n    assert True\n')
    q=LocalJobQueue(root)
    c=EmpireCoder(root)
    spec=specs[swarm._PREDICTIVE_QA_ID]
    packet={'schema_version':'empire.execution-plane-request.v1','lane':'swarm_v6','execution_authority':'none','request':asdict(spec)}
    p=root/'runtime/execution_plane/requests/swarm_v6'/(spec.request_id+'.json')
    p.parent.mkdir(parents=True);p.write_text(json.dumps(packet))
    return root,c,q,p,specs

def test_targeted_qa_is_replay_safe(tmp_path):
    root,c,q,p,_=fixture(tmp_path)
    a=swarm._recover_predictive_requests(root,c,q)
    b=swarm._recover_predictive_requests(root,c,q)
    assert a==b and len(a)==1
    j=q.get(a[0]['job_id'])
    assert j.kind==JobKind.VERIFY and j.payload['verification_scope']=='TEST_EXECUTION_ONLY'
    assert j.payload['execution_authority']=='none'
    assert len(q.list_pending())==1
    assert q.claim_next(kind=None) is None
    assert p.is_file()

def test_tamper_is_held(tmp_path):
    root,c,q,p,_=fixture(tmp_path)
    x=json.loads(p.read_text());x['request']['authority']='internal_write';p.write_text(json.dumps(x))
    assert swarm._recover_predictive_requests(root,c,q)[0]['status']=='HELD_INVALID_OR_UNAVAILABLE'
    assert not q.list_pending()

def test_replay_conflict_is_held(tmp_path):
    root,c,q,p,_=fixture(tmp_path)
    a=swarm._recover_predictive_requests(root,c,q)
    p.write_text(p.read_text()+'\n')
    assert swarm._recover_predictive_requests(root,c,q)[0]['status']=='HELD_INVALID_OR_UNAVAILABLE'
    assert len(q.list_pending())==1
    assert q.get(a[0]['job_id']).payload['request_source_sha256']

def test_failed_plan_reuses_task_and_preserves_failure(tmp_path,monkeypatch):
    root,c,q,p,specs=fixture(tmp_path)
    spec=specs[swarm._PREDICTIVE_VERIFY_ID]
    task=c.create_task(spec.objective)
    job=q.enqueue(task_id=task.id,kind=JobKind.PLAN,payload={'execution_plane_request_id':spec.request_id,'execution_authority':'none','source_ref':spec.source_ref,'allowed_paths':[],'lease_resources':[],'required_tests':list(spec.required_tests)})
    claimed=q.claim_specific(job.id,worker_id='fixture',lease_seconds=120)
    q.fail(claimed,'HermesControlError: OmniRoute has no healthy eligible zero-cost Hermes model candidates')
    monkeypatch.setattr(swarm,'_PREDICTIVE_FAILED_JOB',job.id)
    a=swarm._recover_predictive_requests(root,c,q)
    recovered=next(row for row in a if row['request_id']==spec.request_id)
    assert recovered['task_id']==task.id and recovered['status']=='PENDING'
    assert q.get(job.id).status.value=='FAILED'
    assert len(q.list_pending())==2
    assert swarm._recover_predictive_requests(root,c,q)==a

def test_existing_legacy_verify_not_duplicated(tmp_path):
    root,c,q,p,specs=fixture(tmp_path)
    spec=specs[swarm._PREDICTIVE_QA_ID]
    task=c.create_task(spec.objective)
    q.enqueue(task_id=task.id,kind=JobKind.VERIFY,payload={'execution_plane_request_id':spec.request_id,'tests':list(spec.required_tests)})
    assert swarm._recover_predictive_requests(root,c,q)[0]['status']=='HELD_INVALID_OR_UNAVAILABLE'
    assert len(q.list_pending())==1

def test_targeted_job_drains_without_model_and_retains_terminal_identity(tmp_path):
    import subprocess
    from empire_os.coder.verify_fastpath import drain_verify_jobs
    root,c,q,p,_=fixture(tmp_path)
    subprocess.run(('git','init','-q'),cwd=root,check=True)
    row=swarm._recover_predictive_requests(root,c,q)[0]
    result=drain_verify_jobs(q,max_jobs=1,timeout_seconds=120)
    assert result['completed_count']==1 and result['model_inference'] is False
    j=q.get(row['job_id'])
    assert j.result['verification']['verdict']=='TESTS_ONLY'
    assert not j.result['implementation_verified']
    replay=swarm._recover_predictive_requests(root,c,q)[0]
    assert replay['job_id']==row['job_id'] and replay['status']=='COMPLETED'
    assert not q.list_pending()

def test_history_scan_does_not_hold_global_lock(tmp_path,monkeypatch):
    import fcntl
    root,c,q,p,_=fixture(tmp_path)
    original=q._scan_legacy_verify_unlocked
    def scan(request_id):
        with q.lock_path.open('r+') as handle:
            fcntl.flock(handle.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            fcntl.flock(handle.fileno(),fcntl.LOCK_UN)
        return original(request_id)
    monkeypatch.setattr(q,'_scan_legacy_verify_unlocked',scan)
    assert swarm._recover_predictive_requests(root,c,q)[0]['status']=='PENDING'
    def forbidden(*args): raise AssertionError('replay scanned history')
    monkeypatch.setattr(q,'_scan_legacy_verify_unlocked',forbidden)
    assert swarm._recover_predictive_requests(root,c,q)[0]['status']=='PENDING'

def test_queue_change_between_scan_and_admission_held(tmp_path,monkeypatch):
    root,c,q,p,_=fixture(tmp_path)
    original=q._scan_legacy_verify_unlocked
    def scan(request_id):
        stamp=original(request_id)
        q.enqueue(task_id='concurrent',kind=JobKind.VERIFY,payload={'execution_plane_request_id':request_id})
        return stamp
    monkeypatch.setattr(q,'_scan_legacy_verify_unlocked',scan)
    assert swarm._recover_predictive_requests(root,c,q)[0]['status']=='HELD_INVALID_OR_UNAVAILABLE'
    assert len(q.list_pending())==1

def test_legacy_writer_cannot_duplicate_admitted_child(tmp_path):
    root,c,q,p,_=fixture(tmp_path)
    row=swarm._recover_predictive_requests(root,c,q)[0]
    assert row['status']=='PENDING'
    with pytest.raises(JobQueueError,match='already admitted'):
        q.enqueue(task_id='legacy',kind=JobKind.VERIFY,payload={'execution_plane_request_id':row['request_id']})
    assert len(q.list_pending())==1

def test_scan_budget_fails_closed(tmp_path,monkeypatch):
    import empire_os.coder.jobs as jobs
    root,c,q,p,_=fixture(tmp_path)
    job=q.enqueue(task_id='other',kind=JobKind.PLAN)
    claimed=q.claim_specific(job.id,worker_id='fixture')
    q.fail(claimed,'fixture history')
    times=iter([0,31])
    monkeypatch.setattr(jobs.time,'monotonic',lambda:next(times))
    with pytest.raises(JobQueueError,match='budget'):
        q._scan_legacy_verify_unlocked(swarm._PREDICTIVE_QA_ID)

def test_unrelated_active_enqueue_does_not_block_admission(tmp_path,monkeypatch):
    root,c,q,p,_=fixture(tmp_path)
    original=q._scan_legacy_verify_unlocked
    def scan(request_id):
        stamp=original(request_id)
        q.enqueue(task_id='unrelated',kind=JobKind.PLAN)
        return stamp
    monkeypatch.setattr(q,'_scan_legacy_verify_unlocked',scan)
    assert swarm._recover_predictive_requests(root,c,q)[0]['status']=='PENDING'
    assert len(q.list_pending())==2

def test_history_change_after_scan_blocks_admission(tmp_path,monkeypatch):
    root,c,q,p,_=fixture(tmp_path)
    original=q._scan_legacy_verify_unlocked
    def scan(request_id):
        stamp=original(request_id)
        job=q.enqueue(task_id='concurrent',kind=JobKind.VERIFY,payload={'execution_plane_request_id':request_id})
        claimed=q.claim_specific(job.id,worker_id='fixture')
        q.fail(claimed,'fixture failure')
        return stamp
    monkeypatch.setattr(q,'_scan_legacy_verify_unlocked',scan)
    assert swarm._recover_predictive_requests(root,c,q)[0]['status']=='HELD_INVALID_OR_UNAVAILABLE'
    assert not q.list_pending()

def test_incremental_scan_reuses_verified_history(tmp_path,monkeypatch):
    root,c,q,p,_=fixture(tmp_path)
    def terminal(task):
        j=q.enqueue(task_id=task,kind=JobKind.PLAN)
        j=q.claim_specific(j.id,worker_id='fixture')
        return q.fail(j,'fixture terminal history')
    first=terminal('first')
    second=terminal('second')
    old=q._load_path
    read=[]
    def load(path):
        value=old(path)
        if path.parent==q.failed:
            read.append(value.id)
            if value.id==first.id and read.count(first.id)==1:
                terminal('new')
        return value
    monkeypatch.setattr(q,'_load_path',load)
    stamp=q._scan_legacy_verify_unlocked(swarm._PREDICTIVE_QA_ID)
    assert q._verification_directory_stamp()==stamp
    assert read.count(first.id)==1 and read.count(second.id)==1
    assert len(set(read))==3

def test_incremental_scan_detects_changed_record(tmp_path,monkeypatch):
    root,c,q,p,_=fixture(tmp_path)
    j=q.enqueue(task_id='first',kind=JobKind.VERIFY)
    j=q.claim_specific(j.id,worker_id='fixture')
    j=q.fail(j,'fixture terminal history')
    old=q._load_path
    changed=False
    def load(path):
        nonlocal changed
        value=old(path)
        if path.parent==q.failed and not changed:
            changed=True
            value.payload['execution_plane_request_id']=swarm._PREDICTIVE_QA_ID
            q._write(path,value)
            value.payload={}
        return value
    monkeypatch.setattr(q,'_load_path',load)
    with pytest.raises(JobQueueError,match='legacy verification requires reconciliation'):
        q._scan_legacy_verify_unlocked(swarm._PREDICTIVE_QA_ID)
