# Week 3 Bug Report: ai_generated_oscillator.py
Zunaira Arif

## Observations from running the original script

Running `python ai_generated_oscillator.py` (Python 3.11) stops immediately with:

    AttributeError: module 'scipy.special' has no attribute 'hermite_poly'. Did you mean: 'hermitenorm'?

raised at line 13 inside `harmonic_state`. No energies are printed and no plot appears, so the
other four bugs are hidden behind this crash. They only become visible once line 13 is fixed,
because they produce wrong results without raising any error.

Full output saved in `original_output.txt`.

Units throughout: hbar = m = omega = 1.

---

## Bug 1
- **Location:** `ai_generated_oscillator.py`, line 9 (`energy_levels`)
- **Category:** Wrong physics formula
- **What the AI produced and why it is wrong:** The energies are computed as `hbar * omega * n`,
  giving E_0 = 0. A zero ground-state energy would mean a particle at rest at a precisely known
  position, which violates the uncertainty principle; the oscillator always keeps a zero-point
  energy of hbar*omega/2.
- **Correct code:** `hbar * omega * (n + 0.5)`
- **Citation:** Griffiths, *Introduction to Quantum Mechanics*, Sec. 2.3 (the harmonic oscillator):
  $E_n = \hbar\omega\,(n + \tfrac{1}{2})$

## Bug 2
- **Location:** line 21 (`main`)
- **Category:** Off-by-one error
- **What the AI produced and why it is wrong:** `states = states[1:]` discards the first row, the
  ground state n = 0. Because `enumerate` then restarts the labels at 0, the plot shows only four
  curves and labels each one with the wrong quantum number (the true n = 1 state is labelled n = 0).
- **Correct code:** delete the line, keeping all five states n = 0 to 4.
- **Citation:** Griffiths Sec. 2.3; the allowed states begin at n = 0.

## Bug 3
- **Location:** line 13 (`harmonic_state`)
- **Category:** Hallucinated API
- **What the AI produced and why it is wrong:** `special.hermite_poly(n, x)` does not exist in SciPy.
  Without the Hermite polynomial H_n, the wavefunction has no oscillating structure and none of
  its n nodes, so no state can be computed at all.
- **Correct code:** `special.hermite(n)(x)` (`hermite(n)` returns a polynomial object, which is
  then evaluated at x). SciPy documentation:
  https://docs.scipy.org/doc/scipy/reference/generated/scipy.special.hermite.html
- **Citation:** Griffiths Sec. 2.3.2 (analytic method), Hermite polynomials.

## Bug 4
- **Location:** line 14 (`harmonic_state`)
- **Category:** Incorrect normalization
- **What the AI produced and why it is wrong:** The prefactor is `1/sqrt(n!)`, missing the factors
  2^n and sqrt(pi). The resulting probability densities do not integrate to 1, so they cannot be
  probabilities; for example the ground state density integrates to sqrt(pi), about 1.77.
- **Correct code:** `1.0 / np.sqrt(2**n * math.factorial(n) * np.sqrt(np.pi))`, giving
  $\psi_n(x) = \dfrac{1}{\sqrt{2^n\, n!\,\sqrt{\pi}}}\, H_n(x)\, e^{-x^2/2}$
- **Citation:** Griffiths Sec. 2.3.2 (normalized oscillator eigenstates) and Sec. 1.4 (normalization)
  condition, Eq. 1.__.

## Bug 5
- **Location:** line 26 (`main`)
- **Category:** Wrong output quantity
- **What the AI produced and why it is wrong:** The plot shows `psi`, while the y-axis is labelled
  "Probability density". The wavefunction is signed and goes negative between nodes, but a
  probability density can never be negative. The plot looks physically plausible, which is what
  makes this bug hard to spot.
- **Correct code:** `plt.plot(x, np.abs(psi)**2, label=f"n={n}")`
- **Citation:** Born statistical interpretation, Griffiths Sec. 1.2: probability density $= |\Psi(x,t)|^2$
  probability density $= |\Psi(x,t)|^2$

---

## Verification of the fixed script (`ai_generated_oscillator_debug.py`)
- Printed energies: `[0.5 1.5 2.5 3.5 4.5]`
- Plot (`fixed_densities.png`): five non-negative curves; level n has n nodes.
- Ground-state peak: $|\psi_0(0)|^2 = 1/\sqrt{\pi} \approx 0.564$, matching the plot.
- All 11 physics tests fail on the original script and pass on the fixed script and on the
  AI-regenerated script (see `week03_arif.ipynb`).

## Use of AI tools
Claude (Anthropic, in claude.ai) helped me reason through the physics of each bug and drafted the
corrected script and this report, which I checked and edited. I also tried Claude Sonnet 4.6 (low
effort), which proposed an incorrect fix for Bug 2.