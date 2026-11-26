from pathlib import Path
from hashlib import sha256
import json
import pytest
from scripts import deploy_direct_bsc_buyer_status_release as m

def digest(b):return sha256(b).hexdigest()

def fixture(tmp_path,monkeypatch):
    root=tmp_path/'repo'; page=root/'apps/empire-public-site/out/buy.html'
    page.parent.mkdir(parents=True)
    ev=root/'docs/commercial/original_release_evidence/cinematic_20261122';ev.mkdir(parents=True)
    refs=['_next/static/chunks/fixture-%02d.js'%i for i in range(12)]
    body=('<html>'+''.join('<script src="/'+n+'"></script>' for n in refs)+'</html>').encode()
    page.write_bytes(body); buy=digest(body)
    inventory={'buy.html':buy}
    for n in refs:
        p=page.parent/n;p.parent.mkdir(parents=True,exist_ok=True)
        b=n.encode();p.write_bytes(b);inventory[n]=digest(b)
    for i in range(1065):inventory['fixture-%04d.txt'%i]='a'*64
    assert len(inventory)==1078
    manifest={'schema_version':'empire.website.cinematic_release_candidate.v1','founder_requested_publication':True,
              'source_commit':'91d65af136d7849553adb6b5a8d814e47f5ff76c','candidate_file_count':1078,
              'overlay_page_paths':{'buy.html':buy},'gate_conditions':{'commercial_purchase_execution_unchanged':True,'payment_execution_activated':False}}
    receipt={'schema':'empire.website.public_https_integrity.v1','read_only':True,'results':[{'route':'/buy','http':200,'digest_ok':True}]}
    data={'candidate_release_manifest.json':json.dumps(manifest).encode(),
          'candidate_file_sha256.txt':''.join(h+'  '+n+'\n' for n,h in inventory.items()).encode(),
          'public_https_integrity_receipt.json':json.dumps(receipt).encode(),
          'FOUNDER_GO_LIVE_HANDOFF_20261122.md':b'Founder supplied root operator success receipt: LIVE_LOOPBACK_ROUTES_AND_ART_VERIFIED'}
    for n,b in data.items():(ev/n).write_bytes(b)
    legacy=page.parent/'_next/static/legacy.js';legacy.write_bytes(b'legacy')
    (ev.parent.parent/'DIRECT_BSC_BUY_UI_STATIC_EXPORT_MANIFEST_20261013.json').write_text(json.dumps({'buy_sha256':'0'*64,'assets':[{'path':'_next/static/legacy.js','sha256':digest(b'legacy')}]}))
    monkeypatch.setattr(m,'ROOT',root)
    monkeypatch.setattr(m,'CINEMATIC_RECEIPT_DIR',ev)
    monkeypatch.setattr(m,'CINEMATIC_BUY_SHA',buy)
    monkeypatch.setattr(m,'CINEMATIC_EVIDENCE_PINS',{n:digest(b) for n,b in data.items()})
    return page,ev,legacy,refs

def test_cinematic_guard_evidence_location():
    assert m.CINEMATIC_RECEIPT_DIR==m.ROOT/'docs/commercial/original_release_evidence/cinematic_20261122'
    assert not str(m.CINEMATIC_RECEIPT_DIR).startswith('/home/')


def test_valid_exact_release(tmp_path,monkeypatch):
    fixture(tmp_path,monkeypatch)
    m._published_checkout_verified()

@pytest.mark.parametrize('case',['new_asset','legacy_asset','manifest','inventory','public_receipt','handoff','missing_asset','missing_receipt'])
def test_reject_mutation(tmp_path,monkeypatch,case):
    page,ev,legacy,refs=fixture(tmp_path,monkeypatch)
    p={'new_asset':page.parent/refs[0],'legacy_asset':legacy,'manifest':ev/'candidate_release_manifest.json',
       'inventory':ev/'candidate_file_sha256.txt','public_receipt':ev/'public_https_integrity_receipt.json','handoff':ev/'FOUNDER_GO_LIVE_HANDOFF_20261122.md',
       'missing_asset':page.parent/refs[-1],'missing_receipt':ev/'public_https_integrity_receipt.json'}[case]
    if case.startswith('missing'):p.unlink()
    else:p.write_bytes(p.read_bytes()+b'tamper')
    with pytest.raises((ValueError,OSError)):m._published_checkout_verified()
