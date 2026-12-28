# Mini-Monkey-3 Results

> **Not a measurement (PHX-1151, 2026-12-28).** Nobody rated anything. The scores below are the fixture of a
> unit test, `pid % 4` for `rater_a` and `(pid + 1) % 4` for `rater_b` (`tests/mnlm/test_monkey3.py`), which
> wrote its summary to this directory on every run; `rater_a` and `rater_b` are not people, and no model output
> existed to rate. The mean of 1.60 and the agreement of 80% follow from the arithmetic. Do not cite them.

- **Pairs evaluated**: 10
- **Raters**: rater_a, rater_b
- **Overall mean score**: 1.60 / 3
- **Agreement (within 1 point)**: 80%

## Per-pair results

| Pair | Concept A | Concept B | Scores | Mean |
|------|-----------|-----------|--------|------|
| 1 | Bernoulli's principle | Ohm's law | 1, 2 | 1.5 |
| 2 | Natural selection | Markov chain | 2, 3 | 2.5 |
| 3 | Entropy | Entropy (information theory) | 3, 0 | 1.5 |
| 4 | Immune system | Feedback | 0, 1 | 0.5 |
| 5 | Industrial Revolution | Cellular automaton | 1, 2 | 1.5 |
| 6 | Synaptic plasticity | Bayes' theorem | 2, 3 | 2.5 |
| 7 | Roman Empire | Network theory | 3, 0 | 1.5 |
| 8 | Printing press | Graph theory | 0, 1 | 0.5 |
| 9 | Protein folding | Fixed-point theorem | 1, 2 | 1.5 |
| 10 | Fluid dynamics | Eigenvalues and eigenvectors | 2, 3 | 2.5 |

## Likert scale

- **0**: No correspondence — answer unrelated or hallucinated
- **1**: Weak correspondence — tangential relation but misses the isomorphism
- **2**: Moderate correspondence — partial structural match, some gaps
- **3**: Strong correspondence — correctly identifies the structural isomorphism
