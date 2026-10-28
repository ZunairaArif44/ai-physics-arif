"""OPTIONAL: GUMP1.0 gluon transition form factors with the eta_c LO kernel.

Requires the public GUMP package (GPL-3.0), installed separately:
    pip install git+https://github.com/yuxunguo/GUMP-Global-GPDs
(GUMP1.0 parameters: Guo et al., arXiv:2509.08037; framework: Guo, Ji & Shiells,
JHEP 09 (2022) 215, arXiv:2207.05768.)

Status: recovered from the thesis run of 10 Oct 2026, where it reproduced GUMP's own
transition form factor (14.36506 + 26.30161 i for H at x_B = 0.0392, t = -0.2 GeV^2,
mu = 4.36 GeV) to all printed digits and gave A_UT = -12.9 % at the reference point.
It is NOT executed by this repository's test suite; tests/test_gump_optional.py runs
the same check when GUMP is installed.

tff_gump(xi, t, mu, spe) returns the Mellin-Barnes integral WITHOUT the alpha_s, charge,
decay-constant and C_F/N_c prefactors, i.e. in the normalisation of
gpd_models.MinimalConformal.tff.  spe = 0 for H^g, 1 for E^g.
"""
import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.special import gamma as Gam
from gumpgpd.Parameters import Moment_Sum
from gumpgpd.Evolution import Moment_Evo_LO, inv_flav_trans, AlphaS, nloop_alphaS, f_jpsi
from gumpgpd.Minimizer import Para_Unp_off_forward

CF = 4.0 / 3.0; NC = 3.0; NFEFF = 2      # GUMP evolves with n_f = 2


def cg(j):
    return 2 / (CF * (j + 3)) * 2**(1 + j) * Gam(2.5 + j) / (Gam(1.5) * Gam(3 + j))


def evolved_gluon(j, t, mu, ParaK, shift):
    conf = Moment_Sum(j, t, ParaK)                      # (N,5) flavour basis
    ev = Moment_Evo_LO(j + shift, NFEFF, 1, mu, conf)   # evolution basis
    flv = np.einsum('ij,...j->...i', inv_flav_trans, ev)
    return flv[..., 4]


def tff_gump(xi, t, mu, spe, reJ=0.5, maxIm=120.0, n=500, use_xi=(0, 1, 2)):
    Para = Para_Unp_off_forward[spe]          # (3,5,nansatz,6): xi^0, xi^2, xi^4 terms
    g, w = leggauss(n)
    y = 0.5 * maxIm * (g + 1); wy = 0.5 * maxIm * w
    out = 0.0
    for s in (+1, -1):
        j = reJ + 1j * s * y
        acc = 0.0
        for k in use_xi:
            acc = acc + cg(j + 2 * k) * evolved_gluon(j, t, mu, Para[k], 2 * k)
        out += np.sum(wy * xi**(-j - 1) * acc / 2 * (1j + np.tan(np.pi * j / 2)))
    return out


def gump_prefactor(mu):
    """Prefactor of GUMP's WilsonCoef_DVMP_LO for J/psi: 3 alpha_s (2/3) f_jpsi C_F/N_c."""
    return 3 * AlphaS(nloop_alphaS, NFEFF, mu) * (2.0 / 3.0) * f_jpsi * CF / NC
