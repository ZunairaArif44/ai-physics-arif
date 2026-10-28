"""Week-7 invariant: the beam-helicity asymmetry is fixed by electroweak couplings."""
import sympy as sp
from etac_asym import electroweak as ew


def test_lepton_tensor_factorises_and_real_polarisation_kills_antisymmetric_part():
    ew.derive_lepton_tensor()          # contains the exact-algebra assertions


def test_ALU_from_traces_matches_closed_form():
    v, a = sp.symbols('v a', real=True)
    assert sp.simplify(ew.A_LU_from_traces() - (-2 * v * a / (v**2 + a**2))) == 0


def test_ALU_magnitude_agrees_with_SLD():
    # thesis value sin^2 theta = 0.231 (Z-pole); SLD A_e = 0.1516 +- 0.0021
    assert abs(abs(ew.A_LU(0.231)) - ew.SLD_AE) < ew.SLD_AE_ERR


def test_ALU_sign_convention():
    assert ew.A_LU(0.231) < 0 and ew.A_e(0.231) > 0     # A_LU = -A_e in this helicity convention
