"""Offline NIG linear-regression reference; estimates associations unless identified."""
from dataclasses import dataclass
from datetime import datetime
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.stats import t


@dataclass(frozen=True)
class Prior:
    mean: object
    precision: object  # beta | variance ~ Normal(mean, variance * precision^-1)
    alpha: float       # variance ~ inverse-gamma(alpha, scale=beta)
    beta: float


class Regression:
    def __init__(self, prior, treatment_index, *, min_residual_ss=1e-6, rank_rtol=1e-10):
        self.m0 = np.array(prior.mean, dtype=float, copy=True)
        self.p0 = np.array(prior.precision, dtype=float, copy=True)
        if self.m0.ndim != 1 or not len(self.m0) or self.p0.shape != (len(self.m0),)*2:
            raise ValueError('invalid prior dimensions')
        if not np.isfinite(self.m0).all() or not np.isfinite(self.p0).all() or not np.allclose(self.p0, self.p0.T, rtol=1e-12, atol=1e-12):
            raise ValueError('invalid prior')
        try:
            cho_factor(self.p0, lower=True)
        except np.linalg.LinAlgError as exc:
            raise ValueError('prior precision must be positive definite') from exc
        if not np.isfinite([prior.alpha, prior.beta, min_residual_ss, rank_rtol]).all() or min(prior.alpha, prior.beta, min_residual_ss, rank_rtol) <= 0 or rank_rtol >= 1:
            raise ValueError('invalid hyperparameters or thresholds')
        if type(treatment_index) is not int or not 0 <= treatment_index < len(self.m0):
            raise ValueError('invalid treatment index')
        self.alpha0, self.beta0 = float(prior.alpha), float(prior.beta)
        self.j, self.min_ss, self.rtol = treatment_index, min_residual_ss, rank_rtol
        self.xx = np.zeros_like(self.p0); self.xy = np.zeros_like(self.m0); self.yy = 0.; self.n = 0
        self.batch_ids = set(); self.last_time = None

    def update(self, batch_id, x, y, times):
        if not isinstance(batch_id, str) or not batch_id.strip() or batch_id in self.batch_ids:
            raise ValueError('missing or replayed batch id')
        x = np.asarray(x, dtype=float); y = np.asarray(y, dtype=float)
        if x.ndim != 2 or x.shape[1] != len(self.m0) or not x.shape[0] or y.shape != (x.shape[0],):
            raise ValueError('invalid data shape')
        if not np.isfinite(x).all() or not np.isfinite(y).all():
            raise ValueError('nonfinite data')
        if not isinstance(times, (list, tuple)) or len(times) != len(y):
            raise ValueError('one timestamp per row required')
        if any(not isinstance(v, datetime) or v.tzinfo is None or v.utcoffset() is None for v in times):
            raise ValueError('timezone-aware timestamps required')
        if any(a > b for a, b in zip(times, times[1:])) or (self.last_time is not None and times[0] < self.last_time):
            raise ValueError('timestamps must be ordered across batches')
        xx = self.xx + x.T @ x; xy = self.xy + x.T @ y; yy = self.yy + float(y @ y)
        if not np.isfinite(xx).all() or not np.isfinite(xy).all() or not np.isfinite(yy):
            raise ValueError('sufficient statistics overflow')
        self.xx, self.xy, self.yy = xx, xy, yy
        self.n += len(y); self.batch_ids.add(batch_id); self.last_time = times[-1]

    def posterior(self, level=.95):
        if not self.n or not np.isfinite(level) or not 0 < level < 1:
            raise ValueError('data and valid credible level required')
        # Diagnostics concern the likelihood design, not its regularized posterior.
        eig = np.linalg.eigvalsh(self.xx)
        if eig[-1] <= 0 or eig[0] <= self.rtol * eig[-1]:
            raise ValueError('rank deficient or ill-conditioned design')
        other = [k for k in range(len(self.m0)) if k != self.j]
        residual_ss = float(self.xx[self.j, self.j])
        if other:
            c = self.xx[np.ix_(other, other)]; v = self.xx[other, self.j]
            residual_ss -= float(v @ cho_solve(cho_factor(c, lower=True), v))
        if residual_ss < self.min_ss:
            raise ValueError('weak residualised treatment variation')
        precision = self.p0 + self.xx
        factor = cho_factor(precision, lower=True)
        mean = cho_solve(factor, self.p0 @ self.m0 + self.xy)
        cov_scale = cho_solve(factor, np.eye(len(mean)))
        alpha = self.alpha0 + self.n / 2
        beta = self.beta0 + .5 * (self.yy + self.m0 @ self.p0 @ self.m0 - mean @ precision @ mean)
        if not np.isfinite(beta) or beta <= 0:
            raise ValueError('unstable posterior scale; rescale inputs')
        scale = np.sqrt(beta / alpha * cov_scale[self.j, self.j])
        q = t.ppf((1 + level) / 2, 2 * alpha)
        return {'n': self.n, 'mean': mean, 'precision': precision, 'covariance_scale': cov_scale,
                'alpha': alpha, 'beta': beta, 'df': 2 * alpha,
                'treatment_interval': (float(mean[self.j] - q*scale), float(mean[self.j] + q*scale)),
                'residualised_treatment_ss': residual_ss, 'claim': 'conditional association; identification not established'}

    def sensitivity(self, omitted_effect, omitted_on_treatment):
        """Linear additive omitted U: adjusted effect = fitted effect - gamma * delta.

        gamma is the outcome coefficient of U; delta is the coefficient of T in
        population regression U ~ T + included controls. Inputs are assumptions,
        not learned from the observed data. Prior shrinkage makes this an illustrative
        bias shift, not an exact omitted-variable correction to the posterior.
        """
        if not np.isfinite([omitted_effect, omitted_on_treatment]).all():
            raise ValueError('finite sensitivity assumptions required')
        result = self.posterior(); shift = float(omitted_effect * omitted_on_treatment)
        return {'assumed_bias': shift, 'shifted_estimate': float(result['mean'][self.j] - shift),
                'shifted_interval': tuple(v - shift for v in result['treatment_interval']),
                'interpretation': 'assumption-based illustration; no identification established'}
