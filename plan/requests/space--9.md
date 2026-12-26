FROM: space
TARGET FILE: tahoemap/embed.py (`SVD_ITER`); plan/spec/30-space.md 2.6 (the Param table: `SVD_ITER` 6)
OWNER PACKAGE: space (a spec value: the amendment step decides)
STATUS: open
ROUND: 4 (fix step, review finding SP-R4)
ITEM: 30-space 2.4.5 (krylov_svd), 2.6 (SVD_ITER); A2 (outputs as close to the defined quantity as the PC allows)
CHANGE: the gene vectors are defined as principal coordinates of the standardised fit matrix (doc section 5); at the
  spec's SVD_ITER 6 the Krylov SVD differs from the exact SVD of the same matrix in the trailing components. Measured
  on the fixture (fit 955 x 1,944 contexts, k 32; the stage's own krylov_svd against numpy.linalg.svd):
  n_iter 6: singular values off by up to 1.17e-2 (1.3e-4 over the first 16 components); residual |X v_j - s_j u_j| /
  s_j up to 1.6e-3 (components 1-10), 3.2e-2 (11-22), 5.7e-2 (23-32); unit-vector cosines (what relations ranks) off
  by median 0.016, p99 0.13, max 0.50. n_iter 12: sv 2.6e-3, cosines p99 0.026, max 0.094. n_iter 24: sv 2.4e-5,
  cosines p99 0.0019, max 0.007. Cost: each iteration is two more passes over the tensor (2 n_iter + 2 passes per
  step; 14 at 6, 26 at 12, 50 at 24). One pass of the main step (4 operators in lockstep, k 64 + 20) over the real
  G 62,713 x C 56,600 float32 tensor (14.2 GB) took 4.5 min wall, 11 CPU-min on the shared 4-CPU machine (lockstep
  benchmark at REAL_DIMS, n_iter 1: 4 passes in 18.1 min); memory does not change (the lists per step are the same).
  Requested: decide SVD_ITER (12 doubles the main step's passes, about +54 min at the real size; 24 about +2.7 h), and
  set it in the spec table and embed.py; the per-component residual written since this fix (components.parquet and
  info.json `svd_residual`) shows the result of either choice.
TEST: `python3 tests/test_relations_rules.py --out OUT` on the fixture: output_relations 'norms' (relative error of
  the squared norms against the squared singular values <= 1e-4) PASSes at the chosen value, and
  `embed/components.parquet` svd_residual of components 1-32 is below the value stated in doc section 5.
ANSWER:
