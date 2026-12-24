# The Emergence of Provable Cybersecurity — supplementary artifacts

Copy this `supplementary/` directory alongside the article's `index.qmd`.

## Python experiments (standard library only)

From `supplementary/` run:

```sh
python renewable_trust_simulation.py
python -m unittest -v test_assurance
```

The original Appendix D simulation is retained. The test suite checks the nine input pairs for each of the two three-valued logical operators, nine combinations of System C's binding and migration conditions under a rejected primary assumption, all 3^7 = 2,187 combinations of the release policy's seven mandatory conditions, and missing/unknown evidence, independent recovery, alternative paths and cycle rejection. Ten unittest methods passed. These are tests of a synthetic model and a policy evaluator, not proofs of real system security. The assumed mathematical proof states are inputs. The release evaluator assumes authentic, independently assessed evidence.

## Figure reproduction

```sh
python -m pip install -r requirements-figures.txt
python render_figures.py
```

The two figures in `figures/` are standalone previews derived from the simulation. Both PNG and SVG are included. Direct plotting dependencies are pinned to the versions used for these previews; the entire transitive environment is not locked. The full Quarto article was not rendered.

## Lean example — unverified candidate

`update-policy/UpdatePolicy.lean` assembles the Appendix A snippets. It requires a compatible Lean 4 + Mathlib project. Copy it into that project and run `lake env lean UpdatePolicy.lean`. Review the theorem statements, transitive definitions and `#print axioms` output. Pin the toolchain and Mathlib revision and retain the actual check log before publication. No Lean compilation or kernel check was performed here; no toolchain lock or proof-validation attestation is supplied.

## Publication scope

This bundle contains supplementary code and standalone figures, not the complete article. The main `index.qmd` was unavailable. The proposed FABOM schema and GitHub Actions workflow are conceptual examples and are not implemented or validated by this bundle. No independent proof replay of OpenSSL or Signal was performed.
