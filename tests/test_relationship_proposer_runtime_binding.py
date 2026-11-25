from datetime import datetime,timezone
from pathlib import Path
from uuid import uuid4
import pytest
from empire_os import relationship_review_agent as a
from empire_os import gtm_pipeline_worker as g

def sample(monkeypatch,tmp_path):
    key,pin=next(iter(a.APPROVED_PENDING_PROPOSALS.items()))
    c={'company':pin['company'],'domain':'example.com','review_id':pin['review_id']}
    payload={'p_review_id':pin['review_id'],'p_idempotency_key':key,'p_metadata':{'assessment_receipt_sha256':pin['assessment_sha256'],'proposal_kind':'relationship_first_contact'}}
    monkeypatch.setattr(a,'read',lambda *args:({'cases':[{'company':pin['company']}]},pin['assessment_sha256']))
    monkeypatch.setattr(g,'build_relationship_first_proposal_payload',lambda *args,**kwargs:payload)
    prep={'cases':[{'proposal_key':key,'state':'EXACT_PENDING_PROPOSAL_PREPARED'}]}
    return key,pin,c,payload,prep

def test_exact_scope_and_duplicate_prevention(monkeypatch,tmp_path):
    key,pin,c,payload,prep=sample(monkeypatch,tmp_path)
    receipts={};calls=[];persisted=[]
    def execute(p):
        assert receipts[key]['state']=='ATTEMPT_UNCERTAIN'
        calls.append(p)
        return {'decision':'proposed','intent_id':str(uuid4()),'canonical_status':'pending_approval','authenticated_proposer_verified':True,'outbound_authorized':False,'director_signature_verified':False}
    now=datetime.now(timezone.utc)
    args=(tmp_path,[c],{},prep,[c],receipts,now,lambda:persisted.append(receipts[key]['state']))
    assert a.execute_prepared_proposals(*args,executor=execute)==1
    assert a.execute_prepared_proposals(*args,executor=execute)==0
    assert len(calls)==1 and persisted==['ATTEMPT_UNCERTAIN','PENDING_PROPOSAL_COMMITTED']
    assert a.valid_proposal_receipts(receipts)==receipts

def test_uncertain_failure_never_blindly_retried(monkeypatch,tmp_path):
    key,pin,c,payload,prep=sample(monkeypatch,tmp_path);receipts={};calls=[]
    def execute(p):calls.append(p);raise RuntimeError('private error')
    args=(tmp_path,[c],{},prep,[c],receipts,datetime.now(timezone.utc),lambda:None)
    assert a.execute_prepared_proposals(*args,executor=execute)==0
    assert a.execute_prepared_proposals(*args,executor=execute)==0
    assert len(calls)==1 and receipts[key]['state']=='EXECUTION_HELD'
    assert 'private error' not in str(receipts)

def test_unapproved_or_cached_proposal_cannot_execute(monkeypatch,tmp_path):
    key,pin,c,payload,prep=sample(monkeypatch,tmp_path)
    def forbidden(p):raise AssertionError('unexpected RPC')
    assert a.execute_prepared_proposals(tmp_path,[c],{},prep,[],{},datetime.now(timezone.utc),lambda:None,executor=forbidden)==0
    payload['p_idempotency_key']='unapproved'
    assert a.execute_prepared_proposals(tmp_path,[c],{},prep,[c],{},datetime.now(timezone.utc),lambda:None,executor=forbidden)==0
    with pytest.raises(ValueError):a.execute_pending_proposal(payload)

def test_invalid_receipt_fails_closed():
    with pytest.raises(ValueError):a.valid_proposal_receipts({'unapproved':{}})
