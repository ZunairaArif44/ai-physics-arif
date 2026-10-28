"""Spin asymmetries of e N -> e eta_c N' via Z exchange, gluon channel at leading order.

Formulas (thesis gluon-channel chapter, Eqs. 15.7, 15.8, 15.11):
    W_V = (1-xi^2)|h|^2 - 2 xi^2 Re(h* e) - (xi^2 + t/(4 m_N^2)) |e|^2
    A_UT^{sin(Phi-phi_S)} = -(d/m_N) Im(h* e) / W_V,   d = sqrt((1-xi^2)(t0 - t)) = |Delta_perp|
    A_LU = -2 v_e a_e/(v_e^2 + a_e^2),   A_LT = A_LU * A_UT,   A_UL = A_LL = 0.
h, e are the gluon convolutions of H^g and E^g.
Kinematics: xi = x_B(1+mu)/(2 - x_B(1+mu)), mu = M^2/Q^2;  t0 = -4 xi^2 m_N^2/(1-xi^2).
Factorisation scale mu_F^2 = Q^2 + M^2 (default), or (Q^2 + M^2)/4.
"""
import numpy as np
from . import gpd_models as Mo
from .evolution import evolved_forward, alphas
from .electroweak import A_LU

mN = Mo.mN
MASS = {'etac': 2.9839, 'etab': 9.3987, 'jpsi': 3.0969}     # GeV (PDG)
SIN2W = 0.231                                                # value used in the thesis run
GF = 1.1663788e-5; MZ = 91.1876; GEV2FB = 0.3893794e12
F_ETAC = 0.3947     # GeV, HPQCD, PRD 82, 114504 (2010)


def xi_of(xB, Q2, M):
    mu = M**2 / Q2
    return xB * (1 + mu) / (2 - xB * (1 + mu))


def t0_of(xi):
    return -4 * xi**2 * mN**2 / (1 - xi**2)


# ------------------------------------------------------------------ convolutions per model
def conv_ours(xi, t, Q2, M, mu2, var=2):
    b = Mo.b_gk(Q2, M)
    f0, ap = Mo.kkmz_forward(var)
    Efwd = evolved_forward(f0, mu2, 'kkmz%d' % var)
    Hf = lambda x: Mo.h_gluon(x, mu2) * Mo.profile_ours(x, t, 0.15, b)
    Ef = lambda x: Efwd(x) * Mo.profile_ours(x, t, ap, 0.9 * b)
    h = Mo.MinimalConformal(Hf).tff(xi) / Mo.NORM_TFF
    e = Mo.MinimalConformal(Ef).tff(xi) / Mo.NORM_TFF
    return h, e


def conv_dd(xi, t, Q2, M, mu2, var=2):
    b = Mo.b_gk(Q2, M)
    f0, ap = Mo.kkmz_forward(var)
    Efwd = evolved_forward(f0, mu2, 'kkmz%d' % var)
    fH = lambda be: np.exp(b * t) * be**(-0.15 * t) * Mo.h_gluon(be, mu2)
    fE = lambda be: np.exp(0.9 * b * t) * be**(-ap * t) * Efwd(be)
    h = Mo.conv_even(lambda x: Mo.dd_gpd(x, xi, fH), xi, n=240)
    e = Mo.conv_even(lambda x: Mo.dd_gpd(x, xi, fE), xi, n=240)
    return h, e


def conv_gump(xi, t, Q2, M, mu2, var=None):
    from .gump_bridge import tff_gump          # optional: needs the GUMP package installed
    mu = np.sqrt(mu2)
    return tff_gump(xi, t, mu, 0) / Mo.NORM_TFF, tff_gump(xi, t, mu, 1) / Mo.NORM_TFF


CONV = {'ours': conv_ours, 'dd': conv_dd, 'gump': conv_gump}


# ------------------------------------------------------------------ observables
def observables(h, e, xi, t, sin2w=SIN2W):
    t0 = t0_of(xi)
    d = np.sqrt(max((1 - xi**2) * (t0 - t), 0.0))
    WV = (1 - xi**2) * abs(h)**2 - 2 * xi**2 * (np.conj(h) * e).real - (xi**2 + t / (4 * mN**2)) * abs(e)**2
    AUT = -(d / mN) * (np.conj(h) * e).imag / WV
    alu = A_LU(sin2w)
    return dict(WV=float(WV), AUT=float(AUT), ALU=float(alu), ALT=float(alu * AUT), d=float(d))


def GammaZ(xB, Q2, s):
    y = Q2 / (xB * (s - mN**2)); g2 = (2 * mN * xB)**2 / Q2
    return (GF**2 * xB * (1 - y - g2 * y**2 / 4)
            / (128 * np.pi**5 * Q2 * (1 + g2)**1.5 * (1 + Q2 / MZ**2)**2)), y


def dsigma_etac(WV, xB, Q2, mu2, s=4 * 18 * 275.0, ac=0.5, sin2w=SIN2W):
    """d sigma_UU/(dx_B dQ^2 dt) in fb/GeV^4, integrated over phi and phi_e,
    eta_c via Z, gluon channel only, NRQCD (I_phi/2 = 1). Default s: EIC 18 x 275 GeV."""
    ve, ae = -0.5 + 2 * sin2w, -0.5
    G, y = GammaZ(xB, Q2, s)
    K2 = (8 * np.pi * alphas(mu2) * F_ETAC / (3 * np.sqrt(Q2)))**2
    return (2 * np.pi)**2 * G * (ve**2 + ae**2) * ac**2 * K2 * WV * GEV2FB, y


def run_point(model, meson, Q2, xB, t, scale='QM', var=2):
    M = MASS[meson]
    mu2 = Q2 + M**2 if scale == 'QM' else (Q2 + M**2) / 4
    xi = xi_of(xB, Q2, M)
    h, e = CONV[model](xi, t, Q2, M, mu2, var)
    o = observables(h, e, xi, t)
    o.update(model=model, meson=meson, Q2=Q2, xB=xB, t=t, xi=xi, mu2=mu2, scale=scale, var=var,
             h=[float(h.real), float(h.imag)], e=[float(e.real), float(e.imag)])
    if meson == 'etac':
        o['dsig_fb'], o['y'] = dsigma_etac(o['WV'], xB, Q2, mu2)
    return o
