"""LO evolution checked against the splitting functions, momentum conservation and identity."""
import numpy as np
import pytest
from scipy.integrate import quad
from etac_asym import evolution as Ev, gpd_models as Mo

CF, CA, TF, NF = 4 / 3, 3.0, 0.5, 4


def mellin_P(N):
    """Numerical Mellin moments of the LO splitting functions (alpha_s/2pi normalisation)."""
    qq = quad(lambda x: CF * (1 + x**2) * (x**(N - 1) - 1) / (1 - x), 0, 1)[0]          # plus prescription
    qg = quad(lambda x: x**(N - 1) * 2 * NF * TF * (x**2 + (1 - x)**2), 0, 1)[0]
    gq = quad(lambda x: x**(N - 1) * CF * (1 + (1 - x)**2) / x, 0, 1)[0]
    gg = (quad(lambda x: 2 * CA * (x**N - 1) / (1 - x), 0, 1)[0]                      # x/(1-x)_+
          + quad(lambda x: 2 * CA * x**(N - 1) * ((1 - x) / x + x * (1 - x)), 0, 1)[0]
          + (11 * CA - 4 * NF * TF) / 6)
    return np.array([[qq, qg], [gq, gg]])


@pytest.mark.parametrize("N", [2.0, 3.0, 4.5, 7.0])
def test_anomalous_dimensions_equal_minus_two_P(N):
    G = Ev.gamma_singlet(np.array([N]), NF)[0].real
    assert np.allclose(G, -2 * mellin_P(N), rtol=1e-7, atol=1e-9)


def test_momentum_conservation():
    G = Ev.gamma_singlet(np.array([2.0]), NF)[0]
    assert abs(G[0, 0] + G[1, 0]) < 1e-12 and abs(G[0, 1] + G[1, 1]) < 1e-12
    E = Ev.evolution_matrix(np.array([1.0]), 18.94)[0]          # j = 1  <->  N = 2
    assert abs(E[0, 0] + E[1, 0] - 1) < 1e-12 and abs(E[0, 1] + E[1, 1] - 1) < 1e-12


def test_identity_at_input_scale():
    E = Ev.evolution_matrix(np.array([0.7 + 2j, 1.5]), 4.0)
    assert np.allclose(E, np.eye(2)[None], atol=1e-12)
    f0, _ = Mo.kkmz_forward(2)
    f = Ev.evolved_forward(f0, 4.0, 'id-test')
    xs = np.array([1e-3, 1e-2, 0.1, 0.3])
    assert np.allclose(f(xs), f0(xs), rtol=2e-3)


def test_gump_coupling_convention():
    assert abs(Ev.alphas_fixed_nf(4.0) - 0.305) < 1e-12


def test_gluon_growth_is_sensible():
    """gg-only LO evolution of the GK input from 4 GeV^2 lands within 15% of the GK fit at
    18.94 GeV^2 for x <= 0.01 (the fit includes quark mixing, so equality is not expected)."""
    f = Ev.evolved_forward(lambda x: Mo.h_gluon(x, 4.0), 18.94, 'gk-test')
    for x in (1e-3, 3e-3, 1e-2):
        assert abs(f(x) / Mo.h_gluon(x, 18.94) - 1) < 0.15
