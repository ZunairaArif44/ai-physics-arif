"""Leading-order QCD evolution of gluon forward functions.

Written for this repository (replaces the GUMP evolution operator used in the
10 Oct 2026 thesis run, so that the package has no external physics dependency).

Moments:  O_j = int_0^1 dx x^(j-1) F(x),  F = H^g(x,0,0) = x g(x).
          Since F = x g, O_j is the standard Mellin moment of g with N = j + 1.

LO singlet anomalous dimensions, basis (quark singlet Sigma, gluon g), with
    d O / d ln mu^2 = -(alpha_s / 4 pi) gamma(N) O,
(T_F = 1/2; gamma(N) = -2 P(N), with P(N) the Mellin moments of the LO splitting
functions in the alpha_s/(2 pi) normalisation -- checked numerically in tests/test_evolution.py):
    gamma_qq = C_F [4 S1(N) - 3 - 2/(N(N+1))]
    gamma_qg = -4 T_F n_f (N^2+N+2) / (N(N+1)(N+2))
    gamma_gq = -2 C_F (N^2+N+2) / ((N-1)N(N+1))
    gamma_gg = C_A [4 S1(N) - 11/3 - 4/(N(N-1)) - 4/((N+1)(N+2))] + (4/3) T_F n_f
Momentum conservation at N = 2: gamma_qq + gamma_gq = 0 and gamma_qg + gamma_gg = 0 (tested).

With d alpha_s / d ln mu^2 = -beta0 alpha_s^2/(4 pi), the LO solution is
    O(mu) = (alpha_s(mu)/alpha_s(mu0))^(gamma/beta0) O(mu0),
evaluated by diagonalising the 2x2 matrix.
"""
import numpy as np
from scipy.special import digamma
from scipy.integrate import solve_ivp
from numpy.polynomial.legendre import leggauss

CF, CA, TF = 4.0 / 3.0, 3.0, 0.5
MZ = 91.1876


def S1(N):
    return digamma(N + 1) + np.euler_gamma


def gamma_singlet(N, nf):
    """2x2 LO singlet anomalous-dimension matrix, shape (..., 2, 2), basis (Sigma, g)."""
    N = np.asarray(N, complex)
    s1 = S1(N)
    qq = CF * (4 * s1 - 3 - 2 / (N * (N + 1)))
    qg = -4 * TF * nf * (N**2 + N + 2) / (N * (N + 1) * (N + 2))
    gq = -2 * CF * (N**2 + N + 2) / ((N - 1) * N * (N + 1))
    gg = CA * (4 * s1 - 11.0 / 3 - 4 / (N * (N - 1)) - 4 / ((N + 1) * (N + 2))) + 4.0 / 3 * TF * nf
    G = np.empty(N.shape + (2, 2), complex)
    G[..., 0, 0], G[..., 0, 1], G[..., 1, 0], G[..., 1, 1] = qq, qg, gq, gg
    return G


def alphas(mu2, asMZ=0.118):
    """Two-loop running coupling with flavour thresholds at m_b = 4.18, m_c = 1.27 GeV."""
    def beta(nf):
        b0 = 11 - 2 * nf / 3; b1 = 102 - 38 * nf / 3
        return lambda L, a: [-(b0 * a[0]**2 / (4 * np.pi) + b1 * a[0]**3 / (16 * np.pi**2))]
    a = asMZ; L = np.log(MZ**2)
    for lo, nf in ((4.18**2, 5), (1.27**2, 4)):
        target = max(np.log(mu2), np.log(lo))
        if target < L:
            a = solve_ivp(beta(nf), (L, target), [a], rtol=1e-10, atol=1e-12).y[0, -1]
            L = target
        if np.log(mu2) >= np.log(lo):
            break
    return a


ALPHA_REF, MU_REF = 0.305, 2.0     # GUMP1.0 convention: alpha_s(2 GeV) = 0.305, two loops, fixed n_f


def alphas_fixed_nf(mu2, nf=4, a_ref=ALPHA_REF, mu_ref=MU_REF):
    """Two-loop running at fixed n_f from alpha_s(mu_ref) = a_ref (the convention of the GUMP code)."""
    b0 = 11 - 2 * nf / 3; b1 = 102 - 38 * nf / 3
    rhs = lambda L, a: [-(b0 * a[0]**2 / (4 * np.pi) + b1 * a[0]**3 / (16 * np.pi**2))]
    L0, L1 = np.log(mu_ref**2), np.log(mu2)
    if abs(L1 - L0) < 1e-14:
        return a_ref
    return solve_ivp(rhs, (L0, L1), [a_ref], rtol=1e-11, atol=1e-13).y[0, -1]


def evolution_matrix(j, mu2, mu02=4.0, nf=4, coupling='gump'):
    """LO singlet evolution operator E(j) for gluon-normalised moments O_j (N = j + 1).
    coupling='gump': alpha_s(2 GeV) = 0.305, two loops, fixed n_f (default, as in the thesis run);
    coupling='pdg' : alpha_s(M_Z) = 0.118 with flavour thresholds (alphas())."""
    N = np.asarray(j, complex) + 1.0
    b0 = 11 - 2 * nf / 3
    if coupling == 'gump':
        R = alphas_fixed_nf(mu2, nf) / alphas_fixed_nf(mu02, nf)
    else:
        R = alphas(mu2) / alphas(mu02)
    G = gamma_singlet(N, nf)
    lam, V = np.linalg.eig(G)
    Vi = np.linalg.inv(V)
    D = R**(lam / b0)
    return np.einsum('...ik,...k,...kj->...ij', V, D, Vi)


_CACHE = {}


def evolved_forward(f0, mu2, key, mu02=4.0, nf=4, c=1.0, maxIm=60.0, n=600, coupling='gump'):
    """Evolve a gluon forward function F(x) = H^g(x,0,0) from mu0^2 to mu2 at LO, keeping the
    gluon-gluon element of the singlet operator (quark-singlet input set to zero), as in the
    thesis run. Returns an interpolating function of x on (1e-7, 1)."""
    ck = (key, round(mu2, 8), mu02, nf, coupling)
    if ck in _CACHE:
        return _CACHE[ck]
    from .gpd_models import MinimalConformal
    mc = MinimalConformal(f0)
    g, w = leggauss(n)
    y = 0.5 * maxIm * (g + 1); wy = 0.5 * maxIm * w
    xg = np.logspace(-7, -1e-9, 400)
    val = np.zeros_like(xg)
    for s in (+1, -1):
        j = c + 1j * s * y
        Oev = evolution_matrix(j, mu2, mu02, nf, coupling)[:, 1, 1] * mc.moments(j)
        val += np.real(np.exp(-np.outer(np.log(xg), j)) @ (wy * Oev))
    val /= (2 * np.pi)
    lx = np.log(xg)
    f = lambda x: np.interp(np.log(np.asarray(x, float)), lx, val)
    _CACHE[ck] = f
    return f
