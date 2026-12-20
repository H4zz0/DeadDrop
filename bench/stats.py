"""Estadística mínima per no exagerar diferències petites (només biblioteca estàndard)."""
import math
import random
import statistics


def wilson(k, n, z=1.96):
    """Interval de confiança del 95 % (Wilson) per a una proporció k/n."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def mcnemar_exact(b, c):
    """Test exacte de McNemar (bilateral) per a resultats binaris aparellats.

    b = casos 1 a la tanda A i 0 a la B; c = casos 0 a A i 1 a B.
    """
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def paired_bootstrap(pairs, stat, reps=2000, seed=7, alpha=0.05):
    """IC per bootstrap d'una estadística calculada sobre parelles (a, b)."""
    rng = random.Random(seed)
    n = len(pairs)
    if n == 0:
        return (float("nan"), float("nan"))
    vals = []
    for _ in range(reps):
        sample = [pairs[rng.randrange(n)] for _ in range(n)]
        v = stat(sample)
        if v is not None and not math.isnan(v):
            vals.append(v)
    if not vals:
        return (float("nan"), float("nan"))
    vals.sort()
    lo = vals[int(alpha / 2 * (len(vals) - 1))]
    hi = vals[int((1 - alpha / 2) * (len(vals) - 1))]
    return (lo, hi)


def rel_reduction(pairs):
    """1 - mitjana(b)/mitjana(a): quant baixa B respecte d'A, en relatiu."""
    a = sum(p[0] for p in pairs)
    b = sum(p[1] for p in pairs)
    return None if a == 0 else 1 - b / a


def mean_diff(pairs):
    return statistics.fmean(p[1] - p[0] for p in pairs)


def percentile(xs, q):
    if not xs:
        return float("nan")
    xs = sorted(xs)
    i = (len(xs) - 1) * q
    lo, hi = math.floor(i), math.ceil(i)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)
