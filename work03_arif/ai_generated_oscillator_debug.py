"""Corrected quantum harmonic oscillator script (units: hbar = m = omega = 1)."""
import math
import numpy as np
import matplotlib.pyplot as plt
from scipy import special


def energy_levels(hbar=1.0, omega=1.0, n_levels=5):
    # FIX 1: include the zero-point energy, E_n = hbar*omega*(n + 1/2)
    return np.array([hbar * omega * (n + 0.5) for n in range(n_levels)])


def harmonic_state(n, x):
    # FIX 3: scipy.special.hermite(n) returns a polynomial; evaluate it at x
    herm = special.hermite(n)(x)
    # FIX 4: full normalization constant 1/sqrt(2^n n! sqrt(pi))
    norm = 1.0 / np.sqrt(2**n * math.factorial(n) * np.sqrt(np.pi))
    return norm * np.exp(-x**2 / 2) * herm


def main():
    x = np.linspace(-5, 5, 600)
    states = np.array([harmonic_state(n, x) for n in range(5)])
    # FIX 2: keep all five states; the ground state n = 0 is no longer dropped

    print("First five E_n:", energy_levels())
    plt.figure(figsize=(8, 5))
    for n, psi in enumerate(states):
        # FIX 5: plot the probability density |psi|^2, not the signed psi
        plt.plot(x, np.abs(psi)**2, label=f"n={n}")
    plt.title("Corrected oscillator: probability densities")
    plt.xlabel("x")
    plt.ylabel("Probability density")
    plt.legend()
    plt.tight_layout()
    plt.savefig("fixed_densities.png", dpi=150)
    plt.show()


if __name__ == "__main__":
    main()