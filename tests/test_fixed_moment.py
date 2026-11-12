from decimal import Decimal, localcontext
from itertools import combinations

import pytest

from data8014.fixed_moment import PRECISION, THETAS, allocate, distribution, late
from data8014.task import audit_templates, template_probabilities


@pytest.fixture(scope='module')
def actual():
    audit = audit_templates()
    broad = {k: Decimal(str(v)) for k,v in template_probabilities(audit['broad']).items()}
    narrow = {k: Decimal(str(v)) for k,v in template_probabilities(audit['narrow']).items()}
    return audit, broad, narrow


def test_all_32_cells_moments_exact_quotas_and_reference_limits(actual):
    audit, broad, narrow = actual
    for theta in THETAS:
        for length in range(1,5):
            lam, probs = distribution(broad,length,theta)
            with localcontext() as ctx:
                ctx.prec=PRECISION
                assert abs(sum(probs.values())-1) < Decimal('1e-60')
                assert abs(sum(q*p.count('C') for p,q in probs.items())-Decimal('.5')) < Decimal('1e-60')
                if theta in (None,0):
                    reference = narrow if theta is None else broad
                    assert all(abs(q/4-reference[p]) < Decimal('1e-15') for p,q in probs.items())
            assert all('RC' not in p and p not in audit['excluded_training_aliases'] for p in probs)
            quota=allocate(probs)
            assert sum(quota.values())==2048
            assert sum(p.count('C')*n for p,n in quota.items())==1024
            assert all(abs(Decimal(quota[p])-probs[p]*2048) < Decimal('1.0000000000000000000001') for p in probs)
            assert quota==allocate(probs)


def test_theta_late_fraction_monotonic_and_one_step_zero(actual):
    _,broad,_=actual
    for length in range(1,5):
        fractions=[]
        for theta in (Decimal(i)/2 for i in range(-16,9)):
            _,probs=distribution(broad,length,theta)
            fractions.append(sum(float(q)*late(p) for p,q in probs.items()))
        assert all(0<=x<=1 for x in fractions)
        assert all(a<=b+1e-14 for a,b in zip(fractions,fractions[1:]))
        if length==1: assert fractions==[0]*25
        else: assert all(a<b for a,b in zip(fractions,fractions[1:]))


def test_rounding_dp_is_minimum_and_deterministic_on_small_exhaustive_case():
    probabilities={'R':Decimal('.30'),'C':Decimal('.25'),'CC':Decimal('.20'),'T':Decimal('.25')}
    quota=allocate(probabilities,rows=10,c_tokens=6)
    floors={p:int(q*10) for p,q in probabilities.items()}
    possibilities=[]
    for selected in combinations(sorted(probabilities),10-sum(floors.values())):
        count={p:floors[p]+int(p in selected) for p in floors}
        if sum(count[p]*p.count('C') for p in count)==6:
            error=sum(abs(Decimal(count[p])-probabilities[p]*10) for p in count)
            possibilities.append((error,selected,count))
    assert possibilities
    assert quota==min(possibilities,key=lambda x:(x[0],x[1]))[2]


def test_allocation_rejects_infeasible_or_bad_input():
    with pytest.raises(ValueError): allocate({'R':Decimal('.5'),'C':Decimal('.5')},rows=4,c_tokens=4)
    with pytest.raises(ValueError): allocate({'R':Decimal('.7')})
    with pytest.raises(ValueError): distribution({'R':Decimal(1)},1,0)
