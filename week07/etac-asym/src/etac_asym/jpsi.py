"""Exclusive J/psi electroproduction, gamma* p -> J/psi p, from the same gluon GPDs as the eta_c project.

Cross section (thesis gluon kernel, chapter 9 Sec. 9.4: T_LL = -32 Q/(Q^2+M^2), T_TT = 32 M/(Q^2+M^2),
so sigma_L/sigma_T = Q^2/M^2), in GeV^-4:

    dsigma_T/dt + eps dsigma_L/dt
        = 16 pi^3 M Gamma_ee alpha_s^2(Qbar^2) / (3 alpha (Q^2+M^2)^3)
          * (M^2 + eps Q^2)/(M^2 + Q^2) * xi^2/pi^2 * W_V(xi, t),        Qbar^2 = (Q^2+M^2)/4,

with W_V the same gluon combination as in the eta_c asymmetries (asymmetries.observables).

STATUS: combining the thesis kernel with this cross-section formula is a step that is checked, not assumed.
The check implemented in tests/test_jpsi.py: for a purely imaginary forward amplitude
h = -i pi H0/xi, e = 0, t = 0 the formula reduces exactly (up to 1 - xi^2) to the Ryskin et al. result
    dsigma/dt|_{t=0} = pi^3 Gamma_ee M^3 alpha_s^2(Qbar^2) / (48 alpha Qbar^8) [x g]^2 (1 + Q^2/M^2)
[Ryskin, Roberts, Martin, Levin, Z. Phys. C 76 (1997) 231, hep-ph/9511228] with x g -> H0 and eps = 1.

Constants: M_J/psi = 3.0969 GeV and Gamma(J/psi -> e+e-) = 5.53 keV (Particle Data Group, Review of
Particle Physics, PRD 110 (2024) 030001); both are gold-set items to be re-checked by hand in Week 8.
"""
import numpy as np

from .asymmetries import CONV, MASS, xi_of, t0_of, observables, mN
from .evolution import alphas

M_JPSI = MASS['jpsi']          # GeV
GAMMA_EE = 5.53e-6             # GeV (5.53 keV)
ALPHA_EM = 1 / 137.035999
GEV2_TO_NB = 0.3893794e6       # 1 GeV^-2 = 0.3894 mb = 389379 nb

# validity range of the leading-order description, as stated in the project proposal
Q2_MIN, ABS_T_MAX, W_MIN, W_MAX = 2.0, 1.2, 20.0, 300.0
MODELS = ('ours', 'dd')
SCALES = ('QM', 'QM4')


def x_bjorken(W, Q2):
    """x_B = Q^2 / (W^2 + Q^2 - m_N^2)."""
    return Q2 / (W**2 + Q2 - mN**2)


def sigma_L_over_T(Q2, M=M_JPSI):
    """Longitudinal to transverse ratio of this kernel: Q^2/M^2."""
    return Q2 / M**2


def dsigma_dt_from_WV(WV, xi, Q2, eps=1.0, alpha_s=None, M=M_JPSI, gamma_ee=GAMMA_EE):
    """dsigma_T/dt + eps dsigma_L/dt in nb/GeV^2, given W_V(xi, t). alpha_s defaults to alpha_s(Qbar^2)."""
    if alpha_s is None:
        alpha_s = alphas((Q2 + M**2) / 4)
    pref = 16 * np.pi**3 * M * gamma_ee * alpha_s**2 / (3 * ALPHA_EM * (Q2 + M**2)**3)
    return pref * (M**2 + eps * Q2) / (M**2 + Q2) * xi**2 / np.pi**2 * WV * GEV2_TO_NB


def ryskin_t0(xg, Q2, eps=1.0, alpha_s=None, M=M_JPSI, gamma_ee=GAMMA_EE):
    """Ryskin et al. forward cross section in nb/GeV^2 (eps = 1 form, with the 1 + eps Q^2/M^2 factor)."""
    Qb2 = (Q2 + M**2) / 4
    if alpha_s is None:
        alpha_s = alphas(Qb2)
    return (np.pi**3 * gamma_ee * M**3 * alpha_s**2 / (48 * ALPHA_EM * Qb2**4)
            * xg**2 * (1 + eps * Q2 / M**2) * GEV2_TO_NB)


class OutOfRange(ValueError):
    """A kinematic point outside the range where this leading-order description is used."""


def check_point(W, Q2, abs_t):
    """Raise OutOfRange with a plain-language reason if the point cannot be predicted."""
    if not (W_MIN <= W <= W_MAX):
        raise OutOfRange(f"W = {W} GeV is outside {W_MIN}-{W_MAX} GeV")
    if Q2 < Q2_MIN:
        raise OutOfRange(f"Q^2 = {Q2} GeV^2 is below {Q2_MIN} GeV^2 (perturbative kernel not applicable)")
    if not (0 <= abs_t <= ABS_T_MAX):
        raise OutOfRange(f"|t| = {abs_t} GeV^2 is outside 0-{ABS_T_MAX} GeV^2")
    xi = xi_of(x_bjorken(W, Q2), Q2, M_JPSI)
    if abs_t < -t0_of(xi):
        raise OutOfRange(f"|t| = {abs_t} GeV^2 is below the kinematic minimum |t0| = {-t0_of(xi):.2e} GeV^2")


def predict(W, Q2, abs_t, model='ours', scale='QM', eps=1.0, var=2):
    """Predicted dsigma/dt (nb/GeV^2) and its ingredients at one point (W in GeV, Q2 and |t| in GeV^2).
    scale 'QM': mu_F^2 = Q^2 + M^2;  'QM4': mu_F^2 = (Q^2 + M^2)/4 (the Ryskin scale Qbar^2)."""
    if model not in MODELS:
        raise ValueError(f"model must be one of {MODELS}")
    if scale not in SCALES:
        raise ValueError(f"scale must be one of {SCALES}")
    check_point(W, Q2, abs_t)
    M = M_JPSI
    xB = x_bjorken(W, Q2)
    xi = xi_of(xB, Q2, M)
    t = -abs_t
    mu2 = Q2 + M**2 if scale == 'QM' else (Q2 + M**2) / 4
    h, e = CONV[model](xi, t, Q2, M, mu2, var)
    WV = observables(h, e, xi, t)['WV']
    return dict(W=float(W), Q2=float(Q2), abs_t=float(abs_t), x_B=float(xB), xi=float(xi),
                mu_F2=float(mu2), alpha_s=float(alphas((Q2 + M**2) / 4)), W_V=float(WV),
                dsigma_dt_nb_per_gev2=float(dsigma_dt_from_WV(WV, xi, Q2, eps)),
                sigmaL_over_sigmaT=float(sigma_L_over_T(Q2)), epsilon=float(eps),
                model=model, scale=scale)
