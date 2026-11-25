"""Offline Forge trust-boundary tests; all artifacts below are test fixtures."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from empire_os import intelligence_forge_predictive_adapter as adapter
from empire_os.predictive_cloud_fabric import (
    ExecutionAuthority, PredictiveCloudFabricContext, TenantContextSource,
)

NOW = datetime(2026, 11, 23, tzinfo=timezone.utc)


def private(root, relative, value):
    raw = json.dumps(value).encode()
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    path.chmod(0o600)
    return sha256(raw).hexdigest()


@pytest.fixture
def evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(adapter, 'ORIGINAL_ROOT', tmp_path)
    source = dict(status='INTERNAL_DATASET_BYTES_VERIFIED_RESALE_HELD',
                  source_id=adapter.outcome.DATASET, view=adapter.VIEW,
                  source_sha256='a' * 64, view_sha256='b' * 64,
                  customer_delivery_authorized=False, sales_authorized=False)
    cloud = dict(schema_version='empire.predictive_cloud.status.v2', mode='OBSERVE',
                 execution_authority='none', generated_at=NOW.isoformat(),
                 outreach_sent_by_status=False, payment_action_by_status=False,
                 revenue_recognized_by_status=False, stale_components=[],
                 unavailable_components=[], unknown_freshness_components=[],
                 components={'fabric': {'available': True, 'execution_authority': 'none'}})
    monkeypatch.setattr(adapter, '_read_receipt', lambda *a: {
        'datasets': {adapter.outcome.DATASET: {}}, 'views': {adapter.VIEW: {}}})
    reader = Mock(side_effect=lambda root, dataset, **kw: {
        'dataset_sha256': 'b' * 64 if dataset == adapter.VIEW else 'a' * 64,
        'source_sha256': 'a' * 64})
    monkeypatch.setattr(adapter, 'read_internal_brokerage_rows', reader)
    private(tmp_path, adapter.INDEX_PATH, {'dataset_records': []})
    labels = [{'features_available_after_publisher_edition': '2026-08-03',
               'label_available_after_publisher_edition': adapter.freeze.CUTOFF,
               'label_is_publisher_change_not_business_outcome': True,
               'training_admission_allowed': False}]
    label_raw = json.dumps(labels[0]).encode()
    digest = sha256(label_raw).hexdigest()
    private(tmp_path, adapter.RELATIVE / 'label_objects' /
            ('repd_published_stage_' + digest + '.jsonl'), labels[0])
    frozen = dict(original_source_sha256='a' * 64, frozen_at='2026-11-18T12:00:00+00:00',
                  original_private_label_ledger_sha256=digest, original_label_count=1,
                  score_object_filename='scores.jsonl', model_object_filename='model.json')
    frozen['score_object_sha256'] = private(tmp_path, adapter.freeze.FREEZE_DIR / 'scores.jsonl', {})
    frozen['model_object_sha256'] = private(tmp_path, adapter.freeze.FREEZE_DIR / 'model.json', {})
    pin = private(tmp_path, adapter.freeze.RECEIPT, frozen)
    monkeypatch.setattr(adapter, 'FREEZE_RECEIPT_SHA256', pin)
    # Owner verification is separately tested; this fixture isolates Forge checks.
    monkeypatch.setattr(adapter.freeze, 'verify_frozen_cohort', Mock(return_value={
        **frozen, 'research_scored_projects': 1}))
    return dict(context=PredictiveCloudFabricContext(trace_id='fixture',
                tenant_id='empire_internal', tenant_source=TenantContextSource.SYSTEM),
                source=source, predictive_cloud_status=cloud, now=NOW, original_root=tmp_path)


def test_honest_source_keeps_all_unproven_states_held(evidence):
    result = adapter.inspect_predictive_evidence(**evidence)
    assert result['states']['SOURCE_VERIFIED'] == 'VERIFIED'
    assert result['research_freeze']['model_invocation_verified'] is False
    assert 'NO_ORIGINAL_OUTCOME_RECEIPT' in result['hold_reasons']
    assert all(v == 'HOLD' for k, v in result['states'].items() if k != 'SOURCE_VERIFIED')
    assert result['prediction'] is None and result['status'] == 'HOLD'


@pytest.mark.parametrize('target', ['source', 'predictive_cloud_status'])
@pytest.mark.parametrize('key,value', [
    ('customer_delivery_authorized', True), ('sales_authorized', 'false'),
    ('execution_authority', 'execute_bounded'), ('model_run_verified', True),
    ('MODEL_RUN_VERIFIED', 'VERIFIED'), ('outcome_independently_observed', True),
    ('customer_success', True), ('customer_delivered', True),
    ('calibration_verified', True), ('customer_value_measured', True),
    ('prediction_prospectively_frozen', True), ('production_forecasts_produced', 1),
    ('future_publisher_outcomes_observed', True), ('new_proof_approved', True),
])
def test_caller_promotions_rejected_before_source_verification(evidence, target, key, value):
    evidence[target][key] = value
    result = adapter.inspect_predictive_evidence(**evidence)
    assert set(result['states'].values()) == {'HOLD'}
    assert any(reason.startswith('CALLER_') for reason in result['hold_reasons'])
    adapter.read_internal_brokerage_rows.assert_not_called()


def test_nested_authority_cannot_be_laundered(evidence):
    evidence['predictive_cloud_status']['components']['fabric']['summary'] = {
        'customer_delivery_authorized': True}
    assert adapter.inspect_predictive_evidence(**evidence)['states']['SOURCE_VERIFIED'] == 'HOLD'


@pytest.mark.parametrize('field', ['view_sha256', 'source_sha256'])
def test_source_digest_tampering(evidence, field):
    evidence['source'][field] = 'c' * 64
    result = adapter.inspect_predictive_evidence(**evidence)
    assert result['states']['SOURCE_VERIFIED'] == 'HOLD'
    assert 'CAPSULE_CLOUD_SOURCE_LINEAGE_MISMATCH' in result['hold_reasons']


@pytest.mark.parametrize('offset', [-48, 1])
def test_replayed_or_future_cloud_receipt(evidence, offset):
    evidence['predictive_cloud_status']['generated_at'] = (NOW + timedelta(hours=offset)).isoformat()
    assert adapter.inspect_predictive_evidence(**evidence)['states']['SOURCE_VERIFIED'] == 'HOLD'


@pytest.mark.parametrize('change', [dict(tenant_id='foreign'),
    dict(authority=ExecutionAuthority.EXECUTE_BOUNDED)])
def test_cross_tenant_or_execution_context_denied(evidence, change):
    args = dict(trace_id='fixture', tenant_id='empire_internal', tenant_source=TenantContextSource.SYSTEM)
    args.update(change)
    evidence['context'] = PredictiveCloudFabricContext(**args)
    with pytest.raises(ValueError, match='OBSERVE'):
        adapter.inspect_predictive_evidence(**evidence)


def test_caller_tenant_isolation(evidence):
    evidence['source']['tenant_id'] = 'foreign'
    assert adapter.inspect_predictive_evidence(**evidence)['states']['SOURCE_VERIFIED'] == 'HOLD'


@pytest.mark.parametrize('relative', [Path('../outside'), Path('/etc/passwd')])
def test_path_traversal_rejected(tmp_path, relative):
    with pytest.raises(ValueError, match='PATH_INVALID'):
        adapter._safe_path(tmp_path, relative)


def test_symlink_rejected(evidence):
    path = evidence['original_root'] / adapter.INDEX_PATH
    path.unlink()
    path.symlink_to('/does/not/exist')
    assert 'ORIGINAL_ARTIFACT_SYMLINK_HELD' in adapter.inspect_predictive_evidence(**evidence)['hold_reasons']


def test_pinned_freeze_digest_tampering(evidence):
    (evidence['original_root'] / adapter.freeze.RECEIPT).write_text('{}')
    result = adapter.inspect_predictive_evidence(**evidence)
    assert 'FROZEN_RESEARCH_SHA_MISMATCH' in result['hold_reasons']
    assert result['research_freeze'] is None


@pytest.mark.parametrize('observed_at', ['2026-11-17T00:00:00+00:00', '2026-11-24T00:00:00+00:00'])
def test_leaked_or_future_outcome_rejected(evidence, observed_at):
    root = evidence['original_root']
    frozen = json.loads((root / adapter.freeze.RECEIPT).read_text())
    obj = dict(schema=adapter.outcome.SCHEMA,
               status='VERIFIED_PUBLISHER_STAGE_RESEARCH_PROSPECTIVE_OUTCOMES',
               publisher_release='Q4_2026', frozen_score_sha256=frozen['score_object_sha256'],
               frozen_model_sha256=frozen['model_object_sha256'], frozen_at=frozen['frozen_at'],
               frozen_source_publisher_asof=adapter.freeze.CUTOFF,
               production_model_training_authorized=False, customer_delivery_authorized=False,
               tenant_exposure_authorized=False, outbound_sent=False,
               model_accuracy_approved_for_customer_products=False, research_only=True,
               production_forecasts_produced=0, publisher_first_verified_at=observed_at,
               evaluated_at=observed_at)
    digest = sha256(json.dumps(obj).encode()).hexdigest()
    name = 'repd_2026-11-13_q4_outcomes_' + digest + '.json'
    private(root, adapter.freeze.FREEZE_DIR / name, obj)
    private(root, adapter.outcome.EVIDENCE, dict(
        schema=obj['schema'], status=obj['status'], frozen_score_sha256=obj['frozen_score_sha256'],
        customer_delivery_authorized=False, production_model_training_authorized=False,
        production_forecasts_produced=0, outcome_object_sha256=digest,
        outcome_object_filename=name, recorded_at=observed_at))
    result = adapter.inspect_predictive_evidence(**evidence)
    assert 'OUTCOME_COMPARISON_TIME_LEAKAGE' in result['hold_reasons']
    assert result['research_outcome'] is None


def test_no_calls_or_side_effects(evidence, monkeypatch):
    import socket
    import subprocess
    def forbidden(*args, **kwargs):
        pytest.fail('adapter attempted a side effect')
    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr(subprocess, 'Popen', forbidden)
    monkeypatch.setattr(adapter.freeze, 'freeze_once', forbidden)
    monkeypatch.setattr(adapter.freeze, '_immutable_create', forbidden)
    root = evidence['original_root']
    before = {p.relative_to(root): p.read_bytes() for p in root.rglob('*') if p.is_file()}
    monkeypatch.setattr(Path, 'write_bytes', forbidden)
    monkeypatch.setattr(Path, 'write_text', forbidden)
    result = adapter.inspect_predictive_evidence(**evidence)
    assert result['data_writes'] is False and result['model_executed_by_adapter'] is False
    assert before == {p.relative_to(root): p.read_bytes() for p in root.rglob('*') if p.is_file()}


def test_honest_four_view_verifier(evidence, monkeypatch, capsys):
    from scripts import verify_intelligence_forge_original_readonly_20261122 as verifier
    from empire_os.data_brokerage_enterprise_packaging import VIEWS, SCHEMA
    root = evidence['original_root']
    views = {}
    for name, spec in VIEWS.items():
        raw = b'fixture_column\nfixture_value\n'
        (root / (name + '.csv')).write_bytes(raw)
        views[name] = dict(source_id=spec['source_id'], status='VIEW_VERIFIED_INTERNAL',
                           view_sha256=sha256(raw).hexdigest(), source_sha256='a' * 64)
    monkeypatch.setattr(adapter, 'read_internal_brokerage_rows', lambda root, dataset, **kw: {
        'dataset_sha256': views[dataset]['view_sha256'] if dataset in views else 'a' * 64,
        'source_sha256': 'a' * 64})
    private(root, Path('runtime/data_brokerage/enterprise_product_views_latest.json'), dict(
        schema=SCHEMA, execution_authority='research_only', customer_delivery_authorized=False,
        sales_authorized=False, views=views))
    private(root, Path('runtime/predictive_cloud/status_latest.json'), evidence['predictive_cloud_status'])
    monkeypatch.setattr(verifier, 'ORIGINAL_ROOT', root)
    monkeypatch.setattr(verifier, 'ORIGINAL_DATA_ROOT', root)
    class Clock:
        @staticmethod
        def now(tz):
            return NOW
    monkeypatch.setattr(verifier, 'datetime', Clock)
    assert verifier.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert len(result['records']) == 4
    assert all(row['receipt_verified'] and row['execution_gates_denied'] for row in result['records'])


def test_replayed_outcome_bound_to_other_scores_rejected(evidence):
    root = evidence['original_root']
    private(root, adapter.outcome.EVIDENCE, dict(
        schema=adapter.outcome.SCHEMA,
        status='VERIFIED_PUBLISHER_STAGE_RESEARCH_PROSPECTIVE_OUTCOMES',
        frozen_score_sha256='f' * 64, customer_delivery_authorized=False,
        production_model_training_authorized=False, production_forecasts_produced=0))
    result = adapter.inspect_predictive_evidence(**evidence)
    assert 'OUTCOME_RECEIPT_IDENTITY_OR_AUTHORITY_HOLD' in result['hold_reasons']
    assert result['research_outcome'] is None


def test_future_training_labels_rejected_even_with_matching_digest(evidence, monkeypatch):
    root = evidence['original_root']
    frozen = json.loads((root / adapter.freeze.RECEIPT).read_text())
    label = dict(features_available_after_publisher_edition='2026-11-13',
                 label_available_after_publisher_edition='2026-12-01',
                 label_is_publisher_change_not_business_outcome=True, training_admission_allowed=False)
    digest = sha256(json.dumps(label).encode()).hexdigest()
    private(root, adapter.RELATIVE / 'label_objects' / ('repd_published_stage_' + digest + '.jsonl'), label)
    frozen['original_private_label_ledger_sha256'] = digest
    pin = private(root, adapter.freeze.RECEIPT, frozen)
    monkeypatch.setattr(adapter, 'FREEZE_RECEIPT_SHA256', pin)
    result = adapter.inspect_predictive_evidence(**evidence)
    assert 'ORIGINAL_TRAINING_LINEAGE_OR_TIME_LEAKAGE' in result['hold_reasons']
    assert result['research_freeze'] is None
