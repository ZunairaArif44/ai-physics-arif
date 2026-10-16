"""Physics tests for the quantum harmonic oscillator script (units: hbar = m = omega = 1).

The script under test is chosen with the environment variable OSC_MODULE, so the same
tests can be run against the original (buggy) script and against the fixed script.
"""
import importlib
import os

import matplotlib
matplotlib.use("Agg")  # draw plots off-screen so the tests never open a window
import matplotlib.pyplot as plt
import numpy as np
import pytest
from scipy.integrate import simpson

osc = importlib.import_module(os.environ.get("OSC_MODULE", "ai_generated_oscillator_debug"))

X = np.linspace(-10, 10, 4001)  # wide, fine grid so the integrals are accurate


def test_zero_point_energy():
    """The ground-state energy must be hbar*omega/2 = 0.5, not 0.

    A ground-state energy of zero would describe a particle at rest at a precisely
    known position, which the uncertainty principle forbids.
    """
    assert osc.energy_levels()[0] == pytest.approx(0.5)


def test_energy_spectrum():
    """There must be exactly five levels, E_n = n + 1/2 for n = 0 to 4.

    The oscillator spectrum is equally spaced by hbar*omega and starts at n = 0.
    """
    assert np.allclose(osc.energy_levels(), [0.5, 1.5, 2.5, 3.5, 4.5])


def test_wavefunctions_can_be_computed():
    """Every state psi_n (n = 0 to 4) must be computable and finite on the grid.

    This requires a real SciPy Hermite polynomial; without H_n there is no wavefunction.
    """
    for n in range(5):
        psi = osc.harmonic_state(n, X)
        assert psi.shape == X.shape
        assert np.all(np.isfinite(psi))


@pytest.mark.parametrize("n", range(5))
def test_normalization(n):
    """Born rule: the probability density |psi_n|^2 must integrate to exactly 1 over all x."""
    psi = osc.harmonic_state(n, X)
    assert simpson(np.abs(psi) ** 2, x=X) == pytest.approx(1.0, abs=1e-6)


def test_orthogonality():
    """Eigenstates of the Hamiltonian with different energies must be orthogonal.

    The overlap integral of psi_m and psi_n must vanish for m != n.
    """
    for m in range(5):
        for n in range(m + 1, 5):
            overlap = simpson(osc.harmonic_state(m, X) * osc.harmonic_state(n, X), x=X)
            assert abs(overlap) < 1e-6


def _plotted_lines(monkeypatch, tmp_path):
    """Run the script's main() without opening a window and return the plotted curves."""
    monkeypatch.chdir(tmp_path)  # any image the script saves goes to a temporary folder
    monkeypatch.setattr(plt, "show", lambda *args, **kwargs: None)
    plt.close("all")
    osc.main()
    return plt.gca().get_lines()


def test_plot_includes_all_five_states(monkeypatch, tmp_path):
    """The plot must show five curves labelled n=0 to n=4.

    Dropping the ground state would both lose the most important state and give every
    remaining curve the wrong quantum number.
    """
    lines = _plotted_lines(monkeypatch, tmp_path)
    assert [line.get_label() for line in lines] == [f"n={n}" for n in range(5)]


def test_plotted_quantity_is_probability_density(monkeypatch, tmp_path):
    """The plotted curves must be probability densities.

    A probability density can never be negative, and the n=0 curve must peak at
    |psi_0(0)|^2 = 1/sqrt(pi), about 0.5642.
    """
    lines = _plotted_lines(monkeypatch, tmp_path)
    for line in lines:
        assert np.min(line.get_ydata()) >= 0
    assert np.max(lines[0].get_ydata()) == pytest.approx(1 / np.sqrt(np.pi), rel=1e-3)
