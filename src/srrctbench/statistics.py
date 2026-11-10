"""Review-level confidence intervals and paired comparisons."""
import numpy as np


def bootstrap_mean(values, n_boot=2000, seed=0):
    values = np.asarray(values, dtype=float)
    if values.ndim != 1 or not len(values) or not np.isfinite(values).all() or n_boot < 1:
        raise ValueError("Expected finite review-level values and positive n_boot")
    generator = np.random.default_rng(seed)
    boot = []
    for start in range(0, n_boot, 500):
        indices = generator.integers(0, len(values), size=(min(500, n_boot - start), len(values)))
        boot.extend(values[indices].mean(axis=1))
    lo, hi = np.quantile(boot, [.025, .975])
    return {"mean": float(values.mean()), "ci_lo": float(lo), "ci_hi": float(hi)}


def paired_sign_flip(a, b, n_perm=100000, seed=0):
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if a.shape != b.shape or a.ndim != 1 or not len(a) or not np.isfinite(a).all() or not np.isfinite(b).all() or n_perm < 1:
        raise ValueError("Expected equal-length finite paired review-level values")
    difference = a - b
    difference = difference[difference != 0]
    n = len(difference)
    if n == 0:
        return 1.0
    observed = abs(difference.sum()) - 1e-12
    if n <= 16:
        signs = ((np.arange(2**n)[:, None] >> np.arange(n)) & 1) * 2 - 1
        return float(np.mean(abs(signs @ difference) >= observed))
    generator, count = np.random.default_rng(seed), 0
    for start in range(0, n_perm, 1000):
        signs = generator.integers(0, 2, (min(1000, n_perm - start), n)) * 2 - 1
        count += int(np.sum(abs(signs @ difference) >= observed))
    return (count + 1) / (n_perm + 1)


def holm(pvalues):
    values = np.asarray(pvalues, dtype=float)
    if values.ndim != 1 or not np.isfinite(values).all() or np.any((values < 0) | (values > 1)):
        raise ValueError("P-values must be finite and in [0, 1]")
    order = np.argsort(values)
    corrected = np.maximum.accumulate(values[order] * (len(values) - np.arange(len(values))))
    result = np.empty(len(values))
    result[order] = np.minimum(corrected, 1)
    return result.tolist()
