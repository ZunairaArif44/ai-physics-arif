"""Physics invariants of the asymmetries and reproduction of the thesis reference point."""
import numpy as np
import pytest
from etac_asym import asymmetries as A, gpd_models as Mo

REF = dict(Q2=10.0, xB=0.01, t=-0.3)
THESIS = {'ours': -0.0146, 'dd': -0.0143}        # thesis model-comparison chapter, 10 Oct 2026


@pytest.fixture(scope="module")
def ref_results():
    return {m: A.run_point(m, 'etac', REF['Q2'], REF['xB'], REF['t']) for m in ('ours', 'dd')}


@pytest.mark.parametrize("m", ['ours', 'dd'])
def test_reproduces_thesis_reference_point(ref_results, m):
    assert abs(ref_results[m]['AUT'] - THESIS[m]) < 5e-5      # rounding of the quoted value


@pytest.mark.parametrize("m", ['ours', 'dd'])
def test_positivity_and_bounds(ref_results, m):
    r = ref_results[m]
    assert r['WV'] > 0 and abs(r['AUT']) <= 1


@pytest.mark.parametrize("m", ['ours', 'dd'])
def test_ALT_is_product(ref_results, m):
    r = ref_results[m]
    assert abs(r['ALT'] - r['ALU'] * r['AUT']) < 1e-15


def test_AUT_vanishes_when_E_proportional_to_H():
    xi = A.xi_of(0.01, 10.0, A.MASS['etac'])
    f = lambda be: np.exp(-0.3 * 2.0) * be**(0.045) * Mo.h_gluon(be, 18.94)
    h = Mo.conv_even(lambda x: Mo.dd_gpd(x, xi, f), xi, n=160)
    e = Mo.conv_even(lambda x: Mo.dd_gpd(x, xi, lambda b: 0.3 * f(b)), xi, n=160)
    assert abs(A.observables(h, e, xi, -0.3)['AUT']) < 1e-12


def test_AUT_vanishes_at_t0():
    xi = A.xi_of(0.01, 10.0, A.MASS['etac'])
    o = A.observables(1.0 + 2.0j, 0.3 - 0.5j, xi, A.t0_of(xi))
    assert o['d'] == 0 and o['AUT'] == 0


def test_evolution_of_E_matters():
    """Without evolving E^g the asymmetry changes sign (documented in the thesis chapter)."""
    xi = A.xi_of(0.01, 10.0, A.MASS['etac']); mu2 = 10.0 + A.MASS['etac']**2; t = -0.3
    b = Mo.b_gk(10.0, A.MASS['etac']); f0, ap = Mo.kkmz_forward(2)
    Hf = lambda x: Mo.h_gluon(x, mu2) * Mo.profile_ours(x, t, 0.15, b)
    Ef = lambda x: f0(x) * Mo.profile_ours(x, t, ap, 0.9 * b)
    h = Mo.MinimalConformal(Hf).tff(xi) / Mo.NORM_TFF
    e = Mo.MinimalConformal(Ef).tff(xi) / Mo.NORM_TFF
    assert A.observables(h, e, xi, t)['AUT'] > 0
