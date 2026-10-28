"""Tests of the J/psi cross section (etac_asym.jpsi)."""
import numpy as np
import pytest

from etac_asym import jpsi
from etac_asym.asymmetries import observables


def test_ryskin_limit_exact():
    """Purely imaginary forward amplitude h = -i pi H0/xi, e = 0, t = 0 reproduces Ryskin et al.
    (up to the 1 - xi^2 factor of W_V)."""
    for Q2 in (2.0, 3.2, 10.0, 22.4):
        xi, H0, a_s = 1e-3, 3.7, 0.25
        h = -1j * np.pi * H0 / xi
        WV = observables(h, 0j, xi, 0.0)['WV']
        ours = jpsi.dsigma_dt_from_WV(WV, xi, Q2, eps=1.0, alpha_s=a_s)
        rrml = jpsi.ryskin_t0(H0, Q2, eps=1.0, alpha_s=a_s)
        assert ours == pytest.approx(rrml * (1 - xi**2), rel=1e-12)


def test_sigma_L_over_T():
    """The eps dependence (M^2 + eps Q^2)/(M^2 + Q^2) gives sigma_L/sigma_T = Q^2/M^2."""
    Q2, xi, WV, a_s = 6.0, 2e-3, 1e6, 0.25
    sT = jpsi.dsigma_dt_from_WV(WV, xi, Q2, eps=0.0, alpha_s=a_s)
    sT_plus_L = jpsi.dsigma_dt_from_WV(WV, xi, Q2, eps=1.0, alpha_s=a_s)
    assert (sT_plus_L - sT) / sT == pytest.approx(Q2 / jpsi.M_JPSI**2, rel=1e-12)
    assert jpsi.sigma_L_over_T(Q2) == pytest.approx(Q2 / jpsi.M_JPSI**2)


def test_out_of_range():
    with pytest.raises(jpsi.OutOfRange):
        jpsi.check_point(90.0, 1.0, 0.1)        # Q^2 too small
    with pytest.raises(jpsi.OutOfRange):
        jpsi.check_point(90.0, 5.0, 1.5)        # |t| too large
    with pytest.raises(jpsi.OutOfRange):
        jpsi.check_point(5.0, 5.0, 0.1)         # W too small


def test_prediction_positive_and_falls_with_t():
    """Model prediction at HERA kinematics: positive, falls with |t|, sensible size (1-10^4 nb/GeV^2)."""
    a = jpsi.predict(90.0, 3.2, 0.05, model='dd')
    b = jpsi.predict(90.0, 3.2, 0.5, model='dd')
    assert 1.0 < a['dsigma_dt_nb_per_gev2'] < 1e4
    assert 0 < b['dsigma_dt_nb_per_gev2'] < a['dsigma_dt_nb_per_gev2']
    assert a['sigmaL_over_sigmaT'] == pytest.approx(3.2 / jpsi.M_JPSI**2)
