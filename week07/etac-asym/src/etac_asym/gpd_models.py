"""Gluon GPD models for the eta_c transverse-target asymmetry.

Recovered from the thesis model-comparison pipeline (10 Oct 2026) and repackaged.

Conventions (Diehl, Phys. Rept. 388 (2003) 41, hep-ph/0307382):
    H^g(x,0,0) = x g(x);  H^g and E^g are even in x.
Gluon convolution (thesis gluon-channel chapter, Eq. 10.3):
    h^g(xi,t) = int_{-1}^{1} dx H^g(x,xi,t) / ((x+xi-i0)(x-xi+i0))
              = 2 int_0^1 dx H^g / ((x+xi)(x-xi+i0)).

Models
  'ours' : Goloskokov-Kroll forward gluon input with the reciprocal-Gamma t-profile
           P(x,t) = exp[t(a' ln(1/x) + B)] * exp(-gamma_E z)/Gamma(1+z),  z = a'|t| ln(1/x),
           skewness from the Shuvaev transform (minimal conformal model:
           conformal moments = forward Mellin moments), evaluated by Mellin-Barnes.
  'dd'   : Goloskokov-Kroll / Koempel-Kroll-Metz-Zhou double-distribution model,
           profile power n = 2, t-dependence exp(b t) |beta|^(-a' t).
  'gump' : GUMP1.0 public fit (optional; see gump_bridge.py).

Sources for the inputs
  GK gluon fit:   Goloskokov & Kroll, EPJC 53 (2008) 367, arXiv:0708.3569, Table 1, Eqs. 34, 37.
  E^g variants:   Koempel, Kroll, Metz & Zhou, PRD 85 (2012) 051502, arXiv:1112.1334.
  Shuvaev ratio:  Shuvaev, Golec-Biernat, Martin & Ryskin, PRD 60 (1999) 014015, hep-ph/9902410.
"""
import numpy as np
import mpmath as _mp
from numpy.polynomial.legendre import leggauss
from scipy.special import gamma as Gam, gammaln

_mp.mp.dps = 15
_h2f1 = np.frompyfunc(lambda a, b, c, z: complex(_mp.hyp2f1(a, b, c, z)), 4, 1)


def hyp2f1(a, b, c, z):
    """Gauss hypergeometric function for complex parameters (mpmath, elementwise)."""
    return np.array(_h2f1(a, b, c, z), dtype=complex)


mN = 0.93827
gE = np.euler_gamma
CF = 4.0 / 3.0


# ---------------------------------------------------------------- forward input
def gk_gluon_params(mu2):
    """Goloskokov-Kroll fit to CTEQ6 (EPJC 53, 367 (2008), Table 1 and Eq. 34)."""
    L = np.log(mu2 / 4.0)
    delta = 0.10 + 0.06 * L - 0.0027 * L**2
    c = np.array([2.23 + 0.362 * L, 5.43 - 7.00 * L, -34.0 + 22.5 * L, 40.6 - 21.6 * L])
    return delta, c


def h_gluon(x, mu2):
    """x g(x) at scale mu2 (GK parametrization)."""
    d, c = gk_gluon_params(mu2)
    x = np.asarray(x, float)
    s = sum(c[k] * x**(k / 2.0) for k in range(4))
    return x**(-d) * (1 - x)**5 * s


# E^g forward function at mu0^2 = 4 GeV^2, Koempel-Kroll-Metz-Zhou PRD 85, 051502 (2012)
KKMZ = {2: dict(N=-0.878, delta=0.1, beta=6.0, ap=0.15),
        3: dict(N=-1.017, delta=0.1, beta=6.0, ap=0.10)}
KKMZ_NODE = {4: (3.015, 0.05, 0.10), 5: (-1.974, 0.3, 0.10)}   # N, x0, a'  (their Eq. 9)


def e_gluon(x, var=2):
    p = KKMZ[var]
    x = np.asarray(x, float)
    return p['N'] * x**(-p['delta']) * (1 - x)**p['beta']


def kkmz_forward(var):
    """Forward E^g(x,0,0) at mu0^2 = 4 GeV^2 for KKMZ variants 2-5, and its Regge slope a'."""
    if var in (2, 3):
        return (lambda x: e_gluon(x, var)), KKMZ[var]['ap']
    N, x0, ap = KKMZ_NODE[var]
    return (lambda x: N * np.asarray(x, float)**(-0.1) * (1 - np.asarray(x, float))**6
            * np.tanh(1 - np.asarray(x, float) / x0)), ap


def b_gk(Q2, M):
    """GK slope b = 2.58 + 0.25 ln(m^2/(Q^2+m^2)) GeV^-2 (EPJC 53, 367, Eq. 37)."""
    return 2.58 + 0.25 * np.log(M**2 / (Q2 + M**2))


# ---------------------------------------------------------------- t-profiles
def profile_gk(x, t, ap, b):
    return np.exp(t * (ap * np.log(1.0 / x) + b))


def profile_ours(x, t, ap, B):
    """Reciprocal-Gamma profile; equals the GK exponential to first order in t."""
    z = ap * abs(t) * np.log(1.0 / x)
    return np.exp(t * (ap * np.log(1.0 / x) + B)) * np.exp(-gE * z - gammaln(1.0 + z))


# ---------------------------------------------------------------- DD model
def dd_gpd(x, xi, fwd, nprof=2, ngl=200):
    """GPD from a double distribution
        F(x,xi) = int dbeta dalpha delta(x-beta-xi alpha) f(|beta|) w(beta,alpha),
        w = Gamma(2n+2)/(2^(2n+1) Gamma(n+1)^2) [(1-|b|)^2-a^2]^n/(1-|b|)^(2n+1).
    fwd(beta) is the forward function for beta>0 (even extension for beta<0). Scalar x, |x|<1."""
    x = float(x)
    if xi < 1e-12:
        return fwd(abs(x))
    norm = Gam(2 * nprof + 2) / (2**(2 * nprof + 1) * Gam(nprof + 1)**2)
    g, w = leggauss(ngl)

    def seg(b1, b2):
        if b2 <= b1:
            return 0.0
        u = 0.5 * (g + 1)
        bb = b1 + (b2 - b1) * (3 * u**2 - 2 * u**3)          # endpoint-clustering map
        jac = (b2 - b1) * (6 * u - 6 * u**2) * 0.5
        a = (x - bb) / xi
        ab = np.abs(bb)
        arg = (1 - ab)**2 - a**2
        val = np.where(arg > 0, norm * np.clip(arg, 0, None)**nprof / (1 - ab)**(2 * nprof + 1), 0.0)
        return np.sum(w * jac * val * fwd(ab) / xi)

    total = 0.0
    lo = max((x - xi) / (1 - xi), 1e-14); hi = min((x + xi) / (1 + xi), 1.0)       # beta > 0
    total += seg(lo, hi)
    lo2 = max((x - xi) / (1 + xi), -1.0); hi2 = min((x + xi) / (1 - xi), -1e-14)  # beta < 0
    total += seg(lo2, hi2)
    return total


# ---------------------------------------------------------------- convolution
def conv_even(Hfun, xi, n=400):
    """h = 2 int_0^1 dx H(x)/((x+xi)(x-xi+i0)) for an even GPD, H callable on (0,1).
    Subtraction at x = xi; Im h = -pi H(xi)/xi."""
    Hxi = Hfun(xi)
    pv0 = np.log((1 - xi) / (1 + xi)) / (2 * xi)      # PV int_0^1 dx/(x^2-xi^2)
    tot = 0.0
    for a, b, m in [(0.0, xi, n // 4), (xi, min(1.0, 6 * xi), n // 4), (min(1.0, 6 * xi), 1.0, n // 2)]:
        if b <= a:
            continue
        g, w = leggauss(m)
        if a > 0:
            la, lb = np.log(a), np.log(b)
            xx = np.exp(0.5 * (lb - la) * g + 0.5 * (lb + la)); ww = 0.5 * (lb - la) * w * xx
        else:
            xx = 0.5 * (b - a) * g + 0.5 * (b + a); ww = 0.5 * (b - a) * w
        Hx = np.array([Hfun(v) for v in xx])
        tot += np.sum(ww * (Hx - Hxi) / (xx**2 - xi**2))
    return 2 * (tot + Hxi * pv0) - 1j * np.pi * Hxi / xi


# ---------------------------------------------------------------- minimal conformal (Shuvaev) model
class MinimalConformal:
    """Gluon GPD whose conformal moments equal the forward Mellin moments,
        O_j = int_0^1 dx x^(j-1) H(x,0,t).
    The x-space reconstruction and the LO transition form factor use the gluon conformal
    partial waves in the conventions of GUMP (Guo, Ji & Shiells, JHEP 09 (2022) 215,
    arXiv:2207.05768) and Mueller & Schafer (hep-ph/0509204)."""

    def __init__(self, Hfwd, nL=24000, Lmax=48.0):
        L = np.linspace(0.0, Lmax, nL + 1)
        x = np.exp(-L)
        f = np.zeros_like(L)
        f[1:] = Hfwd(x[1:])
        w = np.full(L.shape, 2.0); w[1::2] = 4.0; w[0] = w[-1] = 1.0     # Simpson weights
        self.L = L
        self.fw = f * w * (L[1] - L[0]) / 3.0

    def moments(self, j):
        j = np.atleast_1d(j)
        return np.exp(-np.outer(j, self.L)) @ self.fw     # int dL e^{-jL} H(e^{-L})

    @staticmethod
    def _pw_over_sin(j, x, xi):
        if x > xi:
            return 1 / np.pi * x**(-j) * hyp2f1(j / 2, (j + 1) / 2, j + 2.5, (xi / x)**2)
        elif x > -xi:
            return (1 / np.sin(np.pi * j) * 2**j * Gam(2.5 + j) / (Gam(0.5) * Gam(j)) * xi**(-j)
                    * (1 + x / xi)**2 * hyp2f1(-1 - j, j + 2, 3, (x + xi) / (2 * xi)))
        return 0.0 * j

    def gpd(self, x, xi, reJ=0.8, maxIm=180.0, n=600):
        g, w = leggauss(n)
        y = 0.5 * maxIm * (g + 1); wy = 0.5 * maxIm * w
        out = 0.0
        for s in (+1, -1):
            j = reJ + 1j * s * y
            O = self.moments(j)
            pw = self._pw_over_sin(j, x, xi) + self._pw_over_sin(j, -x, xi)
            out += np.sum(wy * pw * O)
        return 0.5 * np.real(out)

    def tff(self, xi, reJ=0.5, maxIm=120.0, n=500):
        """Mellin-Barnes LO gluon transition form factor in GUMP normalization
        (without alpha_s, charge, decay-constant and C_F/N_c prefactors):
          int dImJ [ I(j) + I(j*) ],  I = xi^(-j-1) c_j O_j /2 (i + tan(pi j/2)),
          c_j = 2/(C_F (j+3)) * 2^(1+j) Gamma(5/2+j)/(Gamma(3/2) Gamma(3+j)).
        Related to the x-space convolution by tff = NORM_TFF * h (NORM_TFF = -3/4, tested)."""
        g, w = leggauss(n)
        y = 0.5 * maxIm * (g + 1); wy = 0.5 * maxIm * w
        out = 0.0
        for s in (+1, -1):
            j = reJ + 1j * s * y
            cj = 2 / (CF * (j + 3)) * 2**(1 + j) * Gam(2.5 + j) / (Gam(1.5) * Gam(3 + j))
            O = self.moments(j)
            out += np.sum(wy * xi**(-j - 1) * cj * O / 2 * (1j + np.tan(np.pi * j / 2)))
        return out


NORM_TFF = -0.75    # MinimalConformal.tff / conv_even, checked in tests/test_gpd_models.py
