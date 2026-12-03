"""Offline CLI contract using the original Forge fixture strategy."""
import builtins
import io
import json
import socket
import subprocess
from datetime import timedelta
from hashlib import sha256
from pathlib import Path

import pytest

from scripts import run_intelligence_forge_internal_readonly as cli
from empire_os import intelligence_forge_predictive_adapter as adapter
from empire_os.data_brokerage_enterprise_packaging import SCHEMA, VIEWS
from empire_os.intelligence_forge_capsule import verify_capsule_receipt
from test_intelligence_forge_predictive_adapter import evidence, private, NOW

QUESTION = "Which original source evidence is verified?"


@pytest.fixture
def runtime(evidence, monkeypatch):
    root = evidence['original_root']
    views = {}
    for name, spec in VIEWS.items():
        raw = b'private_column\nPRIVATE_ROW_NOT_FOR_STDOUT\n'
        (root / (name + '.csv')).write_bytes(raw)
        views[name] = dict(source_id=spec['source_id'], status='VIEW_VERIFIED_INTERNAL',
                           view_sha256=sha256(raw).hexdigest(), source_sha256='a' * 64)
    manifest = dict(schema=SCHEMA, execution_authority='research_only',
                    customer_delivery_authorized=False, sales_authorized=False, views=views)
    private(root, Path('runtime/data_brokerage/enterprise_product_views_latest.json'), manifest)
    private(root, Path('runtime/predictive_cloud/status_latest.json'), evidence['predictive_cloud_status'])
    monkeypatch.setattr(adapter, 'read_internal_brokerage_rows', lambda root, dataset, **kw: {
        'dataset_sha256': views[dataset]['view_sha256'] if dataset in views else 'a' * 64,
        'source_sha256': 'a' * 64})
    monkeypatch.setattr(cli, 'ORIGINAL_ROOT', root)
    monkeypatch.setattr(cli, 'ORIGINAL_DATA_ROOT', root)
    class Clock:
        @staticmethod
        def now(tz):
            return NOW
    monkeypatch.setattr(cli, 'datetime', Clock)
    return root, evidence['predictive_cloud_status'], manifest


def run(view=adapter.VIEW):
    return cli.main(['--view', view, '--question', QUESTION])


@pytest.mark.parametrize('view', sorted(VIEWS))
def test_capsule_source_checksum_and_no_side_effects(runtime, monkeypatch, capsys, view):
    root = runtime[0]
    before = {p: p.read_bytes() for p in root.rglob('*') if p.is_file()}
    def forbidden(*a, **kw):
        pytest.fail('side effect attempted')
    for module, attr in [(socket, 'socket'), (subprocess, 'Popen'),
                         (Path, 'write_bytes'), (Path, 'write_text'),
                         (adapter.freeze, 'freeze_once')]:
        monkeypatch.setattr(module, attr, forbidden)
    for module in (builtins, io):
        original = module.open
        def readonly(file, mode='r', *a, _open=original, **kw):
            assert not any(c in mode for c in 'wax+')
            return _open(file, mode, *a, **kw)
        monkeypatch.setattr(module, 'open', readonly)
    assert run(view) == 0
    output = capsys.readouterr()
    capsule = json.loads(output.out)
    assert output.err == '' and 'PRIVATE_ROW' not in output.out
    assert verify_capsule_receipt(capsule)
    assert capsule['ground_truth']['source_refs'][0]['sha256'] == runtime[2]['views'][view]['view_sha256']
    assert 'verified_research_insight' not in capsule
    assert capsule['context']['scope'] == 'empire_internal'
    assert capsule['context']['mode'] == 'OBSERVE'
    assert all(v == 'HOLD' for k, v in capsule['predictive_evidence']['states'].items() if k != 'SOURCE_VERIFIED')
    assert capsule['predictive_cloud']['forecast_execution'] == 'NOT_RUN'
    assert before == {p: p.read_bytes() for p in root.rglob('*') if p.is_file()}


@pytest.mark.parametrize('args', [[], ['--view', 'invalid', '--question', QUESTION],
    ['--view', adapter.VIEW, '--question', 'short'],
    ['--view', adapter.VIEW, '--question', 'x' * 501],
    ['--view', adapter.VIEW, '--question', 'bad\nquestion'],
    ['--view', adapter.VIEW, '--question', QUESTION, '--tenant', 'other'],
    ['--view', adapter.VIEW, '--question', QUESTION, '--root', '/tmp'],
    ['--vi', adapter.VIEW, '--question', QUESTION]])
def test_invalid_arguments_do_not_read(args, monkeypatch, capsys):
    monkeypatch.setattr(cli, '_read', lambda *a: pytest.fail('invalid args read evidence'))
    assert cli.main(args) == 2
    output = capsys.readouterr()
    assert output.out == '' and output.err == 'FORGE_INPUT_OR_EVIDENCE_ERROR\n'


@pytest.mark.parametrize('change', ['stale', 'degraded', 'tampered', 'release', 'untrusted'])
def test_hold_is_not_success(runtime, capsys, change):
    root, cloud, manifest = runtime
    if change == 'stale':
        cloud['generated_at'] = (NOW - timedelta(days=2)).isoformat()
    elif change == 'degraded':
        cloud['stale_components'] = ['fabric']
    elif change == 'tampered':
        (root / (adapter.VIEW + '.csv')).write_bytes(b'tampered')
    elif change == 'release':
        manifest['sales_authorized'] = True
    else:
        cloud['customer_value_measured'] = True
    private(root, Path('runtime/predictive_cloud/status_latest.json'), cloud)
    private(root, Path('runtime/data_brokerage/enterprise_product_views_latest.json'), manifest)
    assert run() == 3
    output = capsys.readouterr()
    capsule = json.loads(output.out)
    assert verify_capsule_receipt(capsule)
    assert output.err == 'FORGE_SOURCE_OR_CLOUD_HOLD\n'
    if change in ('tampered', 'release'):
        assert capsule['ground_truth']['status'] == 'EVIDENCE_HELD'
        assert capsule['ground_truth']['source_refs'] == []
    if change != 'degraded':
        assert capsule['predictive_evidence']['states']['SOURCE_VERIFIED'] == 'HOLD'


def test_read_error_never_leaks_private_contents(monkeypatch, capsys):
    def fail(*a):
        raise ValueError('PRIVATE_TOKEN_AND_ROW')
    monkeypatch.setattr(cli, '_read', fail)
    assert run() == 2
    output = capsys.readouterr()
    assert output.out == '' and output.err == 'FORGE_INPUT_OR_EVIDENCE_ERROR\n'


@pytest.mark.parametrize('view', sorted(VIEWS))
def test_untrusted_cloud_is_held_for_every_view(runtime, capsys, view):
    root, cloud, _ = runtime
    cloud['customer_value_measured'] = True
    private(root, Path('runtime/predictive_cloud/status_latest.json'), cloud)
    assert run(view) == 3
    assert json.loads(capsys.readouterr().out)['predictive_evidence']['states']['SOURCE_VERIFIED'] == 'HOLD'


def grouped_source(runtime, view, labels, columns=None):
    import csv
    from empire_os import intelligence_forge_capsule as compiler
    root, _, manifest = runtime
    columns = columns or VIEWS[view]['columns']
    out = io.StringIO(newline='')
    writer = csv.writer(out)
    writer.writerow(columns)
    for label in labels:
        writer.writerow([label if col == compiler._GROUP_DIMENSIONS[view]
                         else 'PRIVATE_CORPORATE_ROW' for col in columns])
    raw = out.getvalue().encode()
    (root / (view + '.csv')).write_bytes(raw)
    manifest['views'][view]['view_sha256'] = sha256(raw).hexdigest()
    private(root, Path('runtime/data_brokerage/enterprise_product_views_latest.json'), manifest)


def run_grouped(view):
    return cli.main(['--view', view, '--question', QUESTION, '--group-counts'])


@pytest.mark.parametrize('view,labels', [
    ('uk_renewable_projects_active_stage_research', ['Battery', 'Wind Onshore']),
    ('uk_healthcare_territory_coverage', ['London', 'Wales']),
    ('us_disaster_territory_activity_sample', ['CA', 'TX']),
    ('us_fda_regulatory_enforcement_landscape', ['device', 'food']),
])
def test_group_counts_exact_private_and_readonly(runtime, monkeypatch, capsys, view, labels):
    grouped_source(runtime, view, [labels[0]] * 3 + [labels[1]] * 2 +
                   ['PRIVATE_PERSON@example.com', '<script>private</script>', '\nPRIVATE', ''])
    root = runtime[0]
    before = {p: p.read_bytes() for p in root.rglob('*') if p.is_file()}
    def forbidden(*a, **kw):
        pytest.fail('side effect attempted')
    for module, attr in [(socket, 'socket'), (subprocess, 'Popen'),
                         (Path, 'write_bytes'), (Path, 'write_text'),
                         (adapter.freeze, 'freeze_once')]:
        monkeypatch.setattr(module, attr, forbidden)
    import os
    original_open = os.open
    def readonly_fd(path, flags, *a, **kw):
        assert not flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
        return original_open(path, flags, *a, **kw)
    monkeypatch.setattr(os, 'open', readonly_fd)
    for module in (builtins, io):
        original = module.open
        def readonly(file, mode='r', *a, _open=original, **kw):
            assert not any(c in mode for c in 'wax+')
            return _open(file, mode, *a, **kw)
        monkeypatch.setattr(module, 'open', readonly)
    assert run_grouped(view) == 0
    output = capsys.readouterr()
    assert 'PRIVATE' not in output.out and '<script>' not in output.out
    capsule = json.loads(output.out)
    insight = capsule['verified_research_insight']
    assert verify_capsule_receipt(capsule)
    assert insight['total_verified_view_rows'] == 9
    assert {r['group']: r['row_count'] for r in insight['top_groups']} == {
        labels[0]: 3, labels[1]: 2, 'REDACTED_UNRECOGNIZED_GROUP': 3, 'UNSPECIFIED': 1}
    assert insight['measure'] == 'DERIVED_RESEARCH_VIEW_ROW_COUNTS'
    assert insight['view_scope'] == VIEWS[view]['scope']
    assert insight['source_sha256'] == capsule['ground_truth']['source_refs'][0]['sha256']
    assert all(insight[k] is True for k in ('internal_only', 'not_buyer_intent', 'no_license', 'non_predictive'))
    assert before == {p: p.read_bytes() for p in root.rglob('*') if p.is_file()}
    capsule['verified_research_insight']['total_verified_view_rows'] = 99
    assert not verify_capsule_receipt(capsule)


@pytest.mark.parametrize('change', ['digest', 'symlink', 'parent_symlink', 'size', 'rows', 'columns', 'release', 'late_digest'])
def test_group_source_fail_closed(runtime, monkeypatch, capsys, change):
    from empire_os import intelligence_forge_capsule as compiler
    view = adapter.VIEW
    grouped_source(runtime, view, ['Battery', 'Battery'])
    path = runtime[0] / (view + '.csv')
    if change == 'digest':
        path.write_bytes(b'PRIVATE_BAD_SOURCE')
    elif change == 'symlink':
        target = path.with_suffix('.private')
        path.rename(target)
        path.symlink_to(target)
    elif change == 'parent_symlink':
        link = runtime[0] / 'alias'
        link.symlink_to(runtime[0], target_is_directory=True)
        monkeypatch.setattr(cli, 'ORIGINAL_DATA_ROOT', link)
    elif change == 'size':
        monkeypatch.setattr(compiler, '_MAX_GROUP_BYTES', 1)
    elif change == 'rows':
        monkeypatch.setattr(compiler, '_MAX_GROUP_ROWS', 1)
    elif change == 'columns':
        grouped_source(runtime, view, ['Battery'], columns=('technology', 'private'))
    elif change == 'late_digest':
        original = cli.compile_verified_group_counts
        def changed(capsule, **kw):
            path.write_bytes(b'PRIVATE_CHANGED_AFTER_VERIFICATION')
            return original(capsule, **kw)
        monkeypatch.setattr(cli, 'compile_verified_group_counts', changed)
    else:
        runtime[2]['sales_authorized'] = True
        private(runtime[0], Path('runtime/data_brokerage/enterprise_product_views_latest.json'), runtime[2])
    assert run_grouped(view) == 2
    output = capsys.readouterr()
    assert output.out == '' and output.err == 'FORGE_INPUT_OR_EVIDENCE_ERROR\n'


def test_group_top_ten_and_stale_hold(runtime, capsys):
    from empire_os import intelligence_forge_capsule as compiler
    view = adapter.VIEW
    labels = sorted(compiler._GROUP_LABELS['technology'])
    grouped_source(runtime, view, labels)
    runtime[1]['stale_components'] = ['fabric']
    private(runtime[0], Path('runtime/predictive_cloud/status_latest.json'), runtime[1])
    assert run_grouped(view) == 3
    capsule = json.loads(capsys.readouterr().out)
    assert capsule['verified_research_insight']['top_groups'] == [
        {'group': label, 'row_count': 1} for label in labels[:10]]
    assert capsule['verified_research_insight']['total_verified_view_rows'] == len(labels)
    assert capsule['predictive_cloud']['forecast_execution'] == 'NOT_RUN'


def test_fabric_join_replay_and_reject_tampering(runtime, monkeypatch, capsys):
    from copy import deepcopy
    from empire_os import intelligence_forge_capsule as compiler
    from empire_os.intelligence_forge_capsule import (
        compile_fabric_research_readback, _canonical,
    )
    from empire_os.predictive_cloud_fabric import (
        PredictiveCloudFabricContext, TenantContextSource,
    )
    from empire_os.predictive_fabric_production_bridge import PredictiveFabricProductionBridge
    view = adapter.VIEW
    grouped_source(runtime, view, ['Battery', 'Battery', 'Wind Onshore'])
    assert run_grouped(view) == 0
    capsule = json.loads(capsys.readouterr().out)
    ref = capsule['ground_truth']['source_refs'][0]
    context = PredictiveCloudFabricContext(trace_id='join-test', tenant_id='empire_internal',
                                           tenant_source=TenantContextSource.SYSTEM)
    summary = dict(dataset_id=view, kind='derived_research_view', source_id=ref['source_id'],
                   verified_data_sha256=ref['sha256'], source_snapshot_sha256=ref['source_sha256'],
                   observed_rows=3, observation_only=True, commercial_licensing_cleared=False,
                   verified_customer_demand=None)
    def segment(label, count):
        return dict(dataset_id=view, source_id=ref['source_id'], dimension='technology',
                    segment_value=label, observed_count=count, metric='published_development_project_rows',
                    derived_view_sha256=ref['sha256'], source_snapshot_sha256=ref['source_sha256'],
                    observation_only=True, independent_buyer_demand_verified=False,
                    commercial_forecast_input_admitted=False)
    bridge = dict(status='VERIFIED_BROKERAGE_INTERNAL_RESEARCH_OBSERVATIONS', dataset_id=view,
                  execution_authority='none', model_training_authorized=False,
                  production_forecast_authorized=False, tenant_exposure_authorized=False,
                  buyer_outreach_authorized=False, commercial_conversion_probability=None,
                  customer_revenue=None, source_version_fingerprint='b' * 64,
                  dataset_summaries=[summary], feature_segments=[segment('Battery', 2),
                  segment('Wind Onshore', 1)], feature_segment_count=2)
    def read(self, **kw):
        assert kw['context'].tenant_id is None and not kw['context'].approved_gates
        assert kw['dataset_id'] == view
        return deepcopy(bridge)
    monkeypatch.setattr(PredictiveFabricProductionBridge, 'read_brokerage_research', read)
    monkeypatch.setattr(compiler, '_FABRIC_JOIN_ROOT', runtime[0])
    def join(c=capsule, ctx=context):
        return compile_fabric_research_readback(c, context=ctx, dataset_root=runtime[0], now=NOW)
    result = join()
    assert join() == result and verify_capsule_receipt(result)
    assert result['predictive_evidence'] == capsule['predictive_evidence']
    assert result['fabric_research_readback']['signed_delivery_receipt'] is False
    assert result['fabric_research_readback']['forecast_receipt'] is False
    for field, value in [('verified_data_sha256', 'f' * 64),
                         ('source_snapshot_sha256', 'f' * 64), ('observed_rows', 4),
                         ('commercial_licensing_cleared', True)]:
        old = summary[field]
        summary[field] = value
        with pytest.raises(ValueError):
            join()
        summary[field] = old
    bridge['feature_segments'][0]['observed_count'] = 1
    with pytest.raises(ValueError):
        join()
    bridge['feature_segments'][0]['observed_count'] = 2
    bridge['dataset_id'] = 'foreign'
    with pytest.raises(ValueError):
        join()
    bridge['dataset_id'] = view
    bad = deepcopy(capsule)
    bad['verified_research_insight']['top_groups'][0]['row_count'] = 9
    bad['receipt_sha256'] = sha256(_canonical({k: v for k, v in bad.items()
                                               if k != 'receipt_sha256'})).hexdigest()
    with pytest.raises(ValueError):
        join(bad)
    with pytest.raises(ValueError):
        join(ctx=PredictiveCloudFabricContext(trace_id='foreign', tenant_id='foreign',
                                             tenant_source=TenantContextSource.AUTHENTICATED))
    bad = deepcopy(capsule)
    bad['predictive_evidence']['states']['MODEL_RUN_VERIFIED'] = 'VERIFIED'
    bad['predictive_evidence']['states']['CALIBRATION_VERIFIED'] = 'VERIFIED'
    bad['guards']['sales_authorized'] = True
    bad['decision']['verified_buyer_intent'] = True
    bad['predictive_cloud']['prediction'] = 'fabricated'
    bad['extra_authority'] = True
    bad['receipt_sha256'] = sha256(_canonical({k: v for k, v in bad.items()
                                               if k != 'receipt_sha256'})).hexdigest()
    clean = join(bad)
    assert clean['predictive_evidence'] == result['predictive_evidence']
    assert clean['guards'] == result['guards']
    assert clean['decision'] == result['decision']
    assert clean['predictive_cloud'] == result['predictive_cloud']
    assert 'extra_authority' not in clean
