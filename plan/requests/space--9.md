FROM: space
TARGET FILE: tahoemap/embed.py (`SVD_ITER`); plan/spec/30-space.md 2.6 (the Param table: `SVD_ITER` 6)
OWNER PACKAGE: space (a spec value: the amendment step decides)
STATUS: applied in amend-r4 (SVD_ITER 24)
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
ANSWER: amend-r4 decides SVD_ITER = 24. Reason: the gene vectors are defined as the principal coordinates of the SVD (doc section 5); the user's rules ask for numbers as close to their mathematical definition as the PC allows, and 24 is the value at which the stage's numbers match that definition on the fixture to the precision the relations rank by (12 still leaves cosine errors up to 0.066); memory does not change, only time. Measured here (scratchpad tool krylov_acc.py: the stage's own BlockOperator and krylov_svd against numpy.linalg.svd of the same standardised fit matrix, run_tests fixture seed 0, fit 955 x 1,944, k 32, no broad component removed): n_iter 6: sv max rel err 8.5e-3 (first 16: 9.8e-5), residual comps 1-10 1.5e-3, 11-22 3.1e-2, 23-32 6.5e-2, unit-vector cosines (all fit-token pairs) median 0.011, p99 0.080, max 0.21, squared-norm relation 4.2e-4; n_iter 12: sv 8.9e-4, residuals 5.7e-6 / 3.0e-3 / 1.7e-2, cosines 0.0023 / 0.018 / 0.066, norms 1.6e-5; n_iter 24: sv 1.1e-5 (first 16: 2.6e-14), residuals 8.3e-11 / 3.1e-5 / 2.0e-3, cosines 0.00016 / 0.0013 / 0.0036, norms 1.0e-7; n_iter 36: cosines max 0.00028. Cost at the real size (request's benchmark, 4.5 min per lockstep pass of the main step): 36 more passes of the main step (about +2.7 h) and of the broad step (3 operators, k 10 + 20). Changed: tahoemap/embed.py SVD_ITER 24 and VERSION 7 (a method change: every OUT redoes embed and the stages after it); plan/spec/30-space.md (and read/space.md) 0.2 table, 2.1, 2.6 Param table, 2.4.5 reads (50 at SVD_ITER 24), doc item 15; docs/vector-space-and-nodal-map.md section 5 (24 (SVD_ITER); the accuracy at 24 with 6 and 12 for comparison) and section 15 (embed 7); tests/test_relations_rules.py graph_tables version check (embed 7); docs/method.md and docs/files.md regenerated (test_docs --regenerate). TEST on the fixture OUT rerun from embed to graph at 24: test_relations_rules --out: 46 PASS, 0 FAIL after the doc change (output_relations 'norms' rel err 6.8e-08, before 4.2e-04 FAIL); embed/components.parquet svd_residual components 1-10 at most 8.3e-11, 11-22 3.1e-5, 23-32 2.0e-3, every space (info.json) below 2.2e-3: below the doc's 1e-9 / 1e-4 / 3e-3. embed took 0.4 min on the fixture.
