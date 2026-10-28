"""GPD-model checks: analytic convolution, moments, forward limit, polynomiality, Shuvaev ratio."""
import numpy as np
import pytest
from numpy.polynomial.legendre import leggauss
from scipy.special import beta as Bfun, gamma as G
from etac_asym import gpd_models as Mo


def test_convolution_analytic():
    xi = 0.03
    h = Mo.conv_even(lambda x: x**2, xi)
    exact = 2 + xi * np.log((1 - xi) / (1 + xi)) - 1j * np.pi * xi
    assert abs(h - exact) < 1e-10


def test_mellin_moments():
    a, b = 0.2, 5.0
    mc = Mo.MinimalConformal(lambda x: x**(-a) * (1 - x)**b)
    for j in (1.0, 2.0, 3.5):
        assert abs(mc.moments(j)[0].real / Bfun(j - a, b + 1) - 1) < 1e-9


def test_dd_forward_limit_and_first_moment():
    f = lambda x: np.asarray(x, float)**(-0.2) * (1 - np.asarray(x, float))**5
    assert abs(Mo.dd_gpd(0.3, 1e-13, f) / f(0.3) - 1) < 1e-12
    xi = 0.1
    g, w = leggauss(120)
    xs = np.concatenate([0.5 * xi * (g + 1), xi + 0.5 * (1 - xi) * (g + 1)])
    ws = np.concatenate([0.5 * xi * w, 0.5 * (1 - xi) * w])
    m1 = np.sum(ws * np.array([Mo.dd_gpd(x, xi, f, ngl=400) for x in xs]))
    assert abs(m1 / Bfun(0.8, 6.0) - 1) < 2e-3          # first moment independent of xi


@pytest.mark.slow
def test_minimal_conformal_forward_limit():
    H0 = lambda x: x**(-0.2) * (1 - x)**5
    mc = Mo.MinimalConformal(H0)
    for x in (0.3, 0.02):
        assert abs(mc.gpd(x, 1e-4, n=300) / H0(x) - 1) < 1e-4


@pytest.mark.slow
def test_shuvaev_skewness_ratio():
    """R = H(xi,xi)/H(2xi,0) for H = x^-lambda (Shuvaev et al., hep-ph/9902410)."""
    lam = 0.2
    mc = Mo.MinimalConformal(lambda x: x**(-lam))
    xi = 1e-2          # x^(-j) oscillates as ln(1/xi) Im j; 600 nodes resolve it up to Im j = 180
    R = mc.gpd(xi, xi, n=600) / (2 * xi)**(-lam)
    Rexact = 2**(2 * lam + 3) / np.sqrt(np.pi) * G(lam + 2.5) / G(lam + 4)
    assert abs(R / Rexact - 1) < 1e-4


@pytest.mark.slow
def test_mellin_barnes_equals_x_space_convolution():
    """MinimalConformal.tff = NORM_TFF * conv_even(x-space GPD)."""
    mc = Mo.MinimalConformal(lambda x: x**(-0.2) * (1 - x)**5)
    xi = 0.05
    hx = Mo.conv_even(lambda x: mc.gpd(x, xi, n=300), xi, n=120)
    assert abs(mc.tff(xi) / hx / Mo.NORM_TFF - 1) < 1e-3
