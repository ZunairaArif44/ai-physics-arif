"""
AI-regenerated quantum harmonic oscillator script.

Prompt used (test-driven): "Write a Python script named ai_regenerated_oscillator.py
that computes and plots the first five energy levels and wavefunctions of the quantum
harmonic oscillator using numpy and scipy, in units hbar = m = omega = 1. It must
define functions energy_levels(), harmonic_state(n, x) and main(), and it must pass
all of the following pytest tests: [full test suite]"

Units: hbar = m = omega = 1
Energy levels: E_n = hbar * omega * (n + 1/2)
Wavefunctions:  psi_n(x) = [1 / sqrt(2^n * n! * sqrt(pi))] * H_n(x) * exp(-x^2 / 2)
"""

import math
import numpy as np
import matplotlib
matplotlib.use("Agg")          # non-interactive backend (safe for testing)
import matplotlib.pyplot as plt
from scipy import special


def energy_levels(hbar=1.0, omega=1.0, n_levels=5):
    """Return the first n_levels energy eigenvalues E_n = hbar*omega*(n + 0.5)."""
    return np.array([hbar * omega * (n + 0.5) for n in range(n_levels)])


def harmonic_state(n, x):
    """
    Return the n-th normalised wavefunction evaluated on the array x.

    psi_n(x) = N_n * H_n(x) * exp(-x^2 / 2)
    where N_n = 1 / sqrt(2^n * n! * sqrt(pi))
    and H_n is the physicists' Hermite polynomial (scipy.special.hermite).
    """
    Hn   = special.hermite(n)(x)
    norm = 1.0 / np.sqrt(2**n * math.factorial(n) * np.sqrt(np.pi))
    return norm * np.exp(-x**2 / 2) * Hn


def main():
    """Compute and plot the probability densities |psi_n(x)|^2 for n = 0..4."""
    x = np.linspace(-5, 5, 600)

    plt.figure(figsize=(8, 5))
    for n in range(5):
        psi = harmonic_state(n, x)
        plt.plot(x, np.abs(psi)**2, label=f"n={n}")

    print("First five E_n:", energy_levels())

    plt.title("Quantum harmonic oscillator: probability densities")
    plt.xlabel("x")
    plt.ylabel("Probability density |ψ(x)|²")
    plt.legend()
    plt.tight_layout()
    plt.savefig("regenerated_densities.png", dpi=150)
    plt.show()


if __name__ == "__main__":
    main()
