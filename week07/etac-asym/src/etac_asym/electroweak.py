"""Beam-helicity asymmetry of e N -> e eta_c N' via Z exchange.

Statement checked here (thesis, asymmetries chapter):
  For a longitudinally polarised exchanged Z (leading twist), the beam-helicity dependence
  enters only through the electron coupling, so
      A_LU = [(v_e - a_e)^2 - (v_e + a_e)^2] / [(v_e - a_e)^2 + (v_e + a_e)^2]
           = -2 v_e a_e / (v_e^2 + a_e^2),
  independent of the GPDs.  With v_e = -1/2 + 2 sin^2(theta_W), a_e = -1/2 this is -A_e;
  the overall sign depends on the helicity convention.

derive_lepton_tensor() proves the two ingredients with exact Dirac algebra (SymPy):
  (1) L^{mu nu}_h = (v - h a)^2 [ S^{mu nu} + h A^{mu nu} ],
      with S symmetric, A antisymmetric, and neither depending on v, a or h;
  (2) any real polarisation vector eps (e.g. eps_L) gives eps_mu eps_nu A^{mu nu} = 0,
      so the contracted rate is proportional to (v - h a)^2.
"""
import sympy as sp

SIN2W_EFF = 0.23153   # PDG effective leptonic mixing angle (LEP+SLD average)
SLD_AE, SLD_AE_ERR = 0.1516, 0.0021   # SLD A_LR / A_e, Phys. Rept. 427 (2006) 257, hep-ex/0509008


def couplings(sin2w=SIN2W_EFF):
    return -0.5 + 2 * sin2w, -0.5


def A_e(sin2w=SIN2W_EFF):
    v, a = couplings(sin2w)
    return 2 * v * a / (v**2 + a**2)


def A_LU(sin2w=SIN2W_EFF):
    """Beam-helicity asymmetry for Z-only, longitudinal-boson exchange (= -A_e)."""
    v, a = couplings(sin2w)
    return -2 * v * a / (v**2 + a**2)


# ------------------------------------------------------------------ exact Dirac algebra
def _gammas():
    I2, Z2 = sp.eye(2), sp.zeros(2)
    sig = [sp.Matrix([[0, 1], [1, 0]]), sp.Matrix([[0, -sp.I], [sp.I, 0]]), sp.Matrix([[1, 0], [0, -1]])]
    blk = lambda A, B, C, D: sp.Matrix(sp.BlockMatrix([[A, B], [C, D]]))
    g0 = blk(I2, Z2, Z2, -I2)                                    # Dirac representation
    gs = [blk(Z2, s, -s, Z2) for s in sig]
    g = [g0] + gs
    g5 = sp.I * g[0] * g[1] * g[2] * g[3]
    return g, g5


def derive_lepton_tensor():
    """Return (L_plus, L_minus, S, A, symbols) and assert the factorisation (1)-(2)."""
    g, g5 = _gammas()
    eta = sp.diag(1, -1, -1, -1)
    v, a = sp.symbols('v a', real=True)
    k = sp.symbols('k0:4', real=True)
    kp = sp.symbols('kp0:4', real=True)
    slash = lambda p: sum((eta[m, m] * p[m] * g[m] for m in range(4)), sp.zeros(4))
    one = sp.eye(4)

    def L(h):
        P = (one + h * g5) / 2
        out = sp.zeros(4)
        for m in range(4):
            for n in range(4):
                Gm = g[m] * (v * one - a * g5)
                Gn = g[n] * (v * one - a * g5)
                out[m, n] = sp.expand((slash(kp) * Gm * P * slash(k) * Gn).trace())
        return out

    Lp, Lm = L(1), L(-1)
    # (1) factorisation
    Sp_ = sp.simplify((Lp / (v - a)**2 + Lm / (v + a)**2) / 2)
    Ap_ = sp.simplify((Lp / (v - a)**2 - Lm / (v + a)**2) / 2)
    assert all(sp.simplify(sp.diff(Sp_[i], s)) == 0 for i in range(16) for s in (v, a)), "S depends on couplings"
    assert all(sp.simplify(sp.diff(Ap_[i], s)) == 0 for i in range(16) for s in (v, a)), "A depends on couplings"
    assert sp.simplify(Sp_ - Sp_.T) == sp.zeros(4), "S not symmetric"
    assert sp.simplify(Ap_ + Ap_.T) == sp.zeros(4), "A not antisymmetric"
    # S equals 4(k'^mu k^nu + k'^nu k^mu - g^{mu nu} k.k')/2 ... compare with the textbook form
    kdot = sum(eta[m, m] * k[m] * kp[m] for m in range(4))
    up = lambda p, m: p[m]                     # contravariant components
    S_text = sp.Matrix(4, 4, lambda m, n: 2 * (up(kp, m) * up(k, n) + up(kp, n) * up(k, m) - eta[m, n] * kdot))
    assert sp.simplify(Sp_ - S_text) == sp.zeros(4), "symmetric part differs from 2(k'k + kk' - g k.k')"
    # (2) a real polarisation vector cannot see the antisymmetric part
    e = sp.symbols('e0:4', real=True)
    cont = sp.expand(sum(e[m] * eta[m, m] * Ap_[m, n] * eta[n, n] * e[n] for m in range(4) for n in range(4)))
    assert cont == 0
    return Lp, Lm, Sp_, Ap_, (v, a, k, kp)


def A_LU_from_traces():
    """A_LU obtained from the contracted traces with a generic real polarisation vector."""
    _, _, S, A, (v, a, k, kp) = derive_lepton_tensor()
    rate = lambda h: (v - h * a)**2           # contraction with real eps: only S survives, common factor
    return sp.simplify((rate(1) - rate(-1)) / (rate(1) + rate(-1)))   # -> -2 v a /(v^2 + a^2)
