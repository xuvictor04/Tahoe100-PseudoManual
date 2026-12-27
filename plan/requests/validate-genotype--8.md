FROM: validate-genotype
TARGET FILE: plan/spec/60-validate-genotype.md (4.3 "Time", 8.3 step 7: VALIDATE-GENOTYPE-N06)
OWNER PACKAGE: plan (the spec owner; no package of 7.3 owns plan/spec)
STATUS: open
ROUND: 6 (fix step, review VG-R2)
ITEM: VALIDATE-GENOTYPE-N06; review VG-R2 (plan/reviews/validate-genotype.md)
CHANGE: Decide the time bound of the genotype part, which the design of 3.6 cannot meet on the test machine.
  The part tests every testable unit on every gene (response and baseline) and every drug-dose with
  comparisons.test_groups, twice (plain and organ-stratified), each with PERMS + 1 = 201 arrangements when
  C(n_alt + n_cmp, n_alt) > 201 (nearly every unit at L = 50). Measured on one CPU of the 4-CPU test machine
  (single-thread BLAS; scripts and logs under the builder's work folder, fix/):
  - per Monte Carlo unit (both calls, four kinds, every gene a target): 0.79 s at G 1,222 (seed-0 fixture, L 18) and
    5.80 s at G 12,220 (the fixture's comparisons arrays tiled 10 x along the genes): 0.475 ms per gene target;
    linear in the targets (the review: 0.145 / 0.473 / 0.579 / 0.726 / 1.421 s for 100 / 305 / 611 / 900 / 1,222
    targets); 70 % of a call is comparisons._contrast (targets x K rows x 201 arrangements);
  - lines tripled (L 54, sides tripled): 1.17 x the time of L 18;
  - at REAL_DIMS: 0.475 ms x 62,713 genes x 1.17 = about 35 s per unit; x U_g 460 = about 4.5 h on one CPU;
  - spawned processes (one block of units each, single-thread BLAS): 4 processes did 8 units in 0.47 x the time
    of one (2.1 x), 2 processes 1.8 x; memory per process at REAL_DIMS is comparisons phase E (2.11 GB, read from
    comparisons.need) plus the part's block, so `--memory-gb 6` allows 2 processes: about 2.5 h;
  - the comparisons arrays reload per call (request validate-genotype--7) costs 0.016 s per call at fixture width;
    at REAL_DIMS (0.946 GB per load) a few seconds per call, minutes in all: not the cause.
  The 60-minute bound of N06 needs about 4.5 x less work on this machine. Options for the plan: (a) keep the design
  and state the bound as measured (about 4.5 h on one CPU of the test machine; the part runs once per data release);
  (b) add parallel unit blocks in spawned processes (`workers` from CPUs and memory, as the build stage does; about
  2.1 x with 4 processes here, more on the user's PC), with need_part holding workers x the per-process phase T;
  (c) test fewer targets per unit (e.g. the genes of each unit's definition gene list or the comparisons-selected
  genes), which changes the D2 table and A4 ("every test is written"); (d) fewer arrangements (PERMS) for this part.
  The builder recommends (a), with (b) as a later speed-up once the plan accepts the memory rule of (b).
TEST: the delivery's section 7 states the measured per-target cost and the REAL_DIMS estimate; acceptance item 6
  (test_scale) records N06 against the bound the plan sets.
ANSWER:
