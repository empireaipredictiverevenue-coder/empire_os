"""Isolated Quant association preview. Production evidence storage is intentionally unavailable."""
from dataclasses import dataclass
from datetime import datetime
from .causal_regression import Prior, Regression

@dataclass(frozen=True)
class FrozenSpec:
    schema_version: str
    prior_version: str
    columns: tuple[str, ...]
    treatment_index: int
    prior: Prior
    min_residual_ss: float = 1e-6
    rank_rtol: float = 1e-10

class SyntheticEvidence:
    """Explicit synthetic-only fixture; never an authentication or durable replay authority."""
    def __init__(self, tenant_id, spec, rows):
        self.tenant_id, self.spec, self.rows = tenant_id, spec, rows

def production_preview(*args, **kwargs):
    raise RuntimeError('canonical tenant-scoped durable evidence and replay transaction unavailable')

def synthetic_preview(*, tenant_id, spec, evidence):
    if not isinstance(evidence, SyntheticEvidence) or not tenant_id or evidence.tenant_id != tenant_id:
        raise ValueError('synthetic evidence and matching tenant required')
    if evidence.spec is not spec or not spec.schema_version or not spec.prior_version:
        raise ValueError('frozen schema and prior version mismatch')
    if not spec.columns or len(set(spec.columns)) != len(spec.columns) or any(not isinstance(c, str) or not c.strip() for c in spec.columns):
        raise ValueError('invalid design columns')
    rows = evidence.rows
    if not rows:
        raise ValueError('empty cohort')
    ids = set(); x = []; y = []; times = []
    for row in rows:
        if row.get('tenant_id') != tenant_id:
            raise ValueError('tenant mismatch')
        ident = row.get('observation_id')
        if not isinstance(ident, str) or not ident.strip() or ident in ids:
            raise ValueError('missing or replayed observation')
        ids.add(ident)
        if not row.get('synthetic_provenance_ref') or row.get('schema_version') != spec.schema_version or row.get('prior_version') != spec.prior_version:
            raise ValueError('missing provenance or version mismatch')
        values = row.get('features')
        if not isinstance(values, dict) or set(values) != set(spec.columns):
            raise ValueError('feature schema mismatch')
        when = row.get('observed_at')
        if not isinstance(when, datetime):
            raise ValueError('observation timestamp required')
        x.append([values[c] for c in spec.columns]); y.append(row['outcome']); times.append(when)
    model = Regression(spec.prior, spec.treatment_index, min_residual_ss=spec.min_residual_ss, rank_rtol=spec.rank_rtol)
    model.update('synthetic-cohort', x, y, times)
    result = model.posterior()
    return {'schema_version': 'empire.quant_association_preview.v1', 'design_schema_version': spec.schema_version,
            'prior_version': spec.prior_version, 'tenant_id': tenant_id, 'sample_count': result['n'],
            'treatment': spec.columns[spec.treatment_index], 'estimate': float(result['mean'][spec.treatment_index]),
            'interval_95': result['treatment_interval'], 'residualised_treatment_ss': result['residualised_treatment_ss'],
            'provenance_refs': sorted({r['synthetic_provenance_ref'] for r in rows}),
            'claim': result['claim'], 'synthetic_only': True, 'execution_authority': 'none', 'model_weight_mutation': False}
