"""Exact-count allocation for the fixed-C-moment late-context experiment."""
from decimal import Decimal, ROUND_FLOOR, localcontext

PRECISION = 70
SNAP = Decimal('1e-50')
THETAS = (None, -8, -6, -4, -2, 0, 2, 4)


def late(program):
    return int('C' in program[1:])


def distribution(broad, length, theta):
    """Tilt B within one length and solve the conditional C moment."""
    if (length not in range(1, 5) or (theta is not None and
            (type(theta) not in (int, Decimal) or not Decimal(-8) <= theta <= Decimal(4)))):
        raise ValueError('Unapproved length or theta')
    with localcontext() as ctx:
        ctx.prec = PRECISION
        programs = sorted(p for p in broad if len(p) == length and (theta is not None or not late(p)))
        if not programs or any(Decimal(str(broad[p])) <= 0 for p in programs):
            raise ValueError('Invalid broad probability support')
        log_base = {p: Decimal(str(broad[p])).ln() for p in programs}
        def probabilities(lam):
            logs = {p: log_base[p] + (Decimal(theta) * late(p) if theta is not None else 0) + lam * p.count('C') for p in programs}
            maximum = max(logs.values())
            weights = {p: (value - maximum).exp() for p, value in logs.items()}
            total = sum(weights.values())
            return {p: value / total for p, value in weights.items()}
        lo, hi = Decimal(-100), Decimal(100)
        def moment(values):
            return sum(values[p] * p.count('C') for p in programs)
        if not moment(probabilities(lo)) < Decimal('0.5') < moment(probabilities(hi)):
            raise ValueError('Moment is not bracketed')
        for _ in range(280):
            mid = (lo + hi) / 2
            if moment(probabilities(mid)) < Decimal('0.5'):
                lo = mid
            else:
                hi = mid
        lam = (lo + hi) / 2
        result = probabilities(lam)
        if abs(moment(result) - Decimal('0.5')) > Decimal('1e-60'):
            raise ValueError('Moment solution did not converge')
        return +lam, {key: +value for key, value in result.items()}


def allocate(probabilities, rows=2048, c_tokens=1024):
    """Choose floor/ceil counts minimizing total absolute rounding error.

    Ties use the lexicographically smallest tuple of rounded-up programs.
    A documented snap handles Decimal representation error at exact integers.
    """
    if type(rows) is not int or type(c_tokens) is not int or rows <= 0 or c_tokens < 0:
        raise ValueError('Invalid allocation targets')
    with localcontext() as ctx:
        ctx.prec = PRECISION
        programs = sorted(probabilities)
        if not programs or any(not isinstance(probabilities[p], Decimal) or probabilities[p] < 0 for p in programs):
            raise ValueError('Invalid allocation probabilities')
        if abs(sum(probabilities.values())-Decimal(1)) > Decimal('1e-60'):
            raise ValueError('Probabilities do not sum to one')
        ideal = {p: probabilities[p] * rows for p in programs}
        for p, value in ideal.items():
            nearest = value.to_integral_value()
            if abs(value-nearest) < SNAP:
                ideal[p] = nearest
        floors = {p: int(value.to_integral_value(rounding=ROUND_FLOOR)) for p, value in ideal.items()}
        remaining = rows-sum(floors.values())
        remaining_c = c_tokens-sum(floors[p]*p.count('C') for p in programs)
        if remaining < 0 or remaining_c < 0:
            raise ValueError('Infeasible snapped floor allocation')
        # Each state holds incremental L1 cost and the sorted selected programs.
        states = {(0, 0): (Decimal(0), ())}
        for p in programs:
            fraction = ideal[p]-floors[p]
            if fraction == 0:
                continue
            nxt = dict(states)
            for (count, csum), (cost, selected) in states.items():
                key = count+1, csum+p.count('C')
                if key[0] > remaining or key[1] > remaining_c:
                    continue
                candidate = (cost+1-2*fraction, selected+(p,))
                if key not in nxt or candidate < nxt[key]:
                    nxt[key] = candidate
            states = nxt
        if (remaining, remaining_c) not in states:
            raise ValueError('No exact floor/ceil quota satisfies both constraints')
        counts = dict(floors)
        for p in states[remaining, remaining_c][1]: counts[p] += 1
        if sum(counts.values()) != rows or sum(counts[p]*p.count('C') for p in programs) != c_tokens:
            raise AssertionError('Allocation invariant failed')
        return counts
