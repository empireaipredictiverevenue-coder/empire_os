"""Verify the actual private Graphify release generations in isolation."""
import json
import shutil
from hashlib import sha256
from pathlib import Path

from empire_os import graphify_deployment_gate as gate

ROOT = Path('/srv/empire_os')


def test_immutable_private_graph_release_chain_with_real_source_receipts(tmp_path):
    def copy(source, destination):
        target = tmp_path / destination
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / source, target)
        target.chmod(0o600)

    def generation(backup, receipt):
        packet = json.loads((tmp_path / receipt).read_text())
        for name, live, key in (('graph.json', gate.GRAPH, 'current_graph_sha256'),
                                ('manifest.json', gate.MANIFEST, 'current_manifest_sha256')):
            source = backup + '/' + name if backup else live
            assert sha256((ROOT / source).read_bytes()).hexdigest() == packet[key]
            copy(source, live)

    for rel in (gate.RELEASE, gate.BACKUP + '/graph.json', gate.BACKUP + '/manifest.json'):
        copy(rel, rel)
    generation(gate.NEXT_BACKUP, gate.RELEASE)
    assert gate.verify_release_custody(tmp_path)['release_generation'] == 'ORIGINAL_ATTESTED_CODE'

    for rel in (gate.NEXT_RELEASE, gate.NEXT_BACKUP + '/graph.json', gate.NEXT_BACKUP + '/manifest.json'):
        copy(rel, rel)
    generation(gate.CURRENT_BACKUP, gate.NEXT_RELEASE)
    assert gate.verify_release_custody(tmp_path)['release_generation'] == 'IMPLEMENT_ADMISSION_REFRESH'

    for rel in (gate.CURRENT_RELEASE, gate.CURRENT_BACKUP + '/graph.json', gate.CURRENT_BACKUP + '/manifest.json'):
        copy(rel, rel)
    generation(None, gate.CURRENT_RELEASE)
    assert gate.verify_release_custody(tmp_path)['release_generation'] == 'CURRENT_CODE_PROJECTION'
    receipt = tmp_path / gate.CURRENT_RELEASE
    packet = json.loads(receipt.read_text())
    packet['prior_graph_file_sha256'] = '0' * 64
    receipt.write_text(json.dumps(packet))
    assert gate.verify_release_custody(tmp_path)['status'] == 'DEPLOYMENT_HOLD'
