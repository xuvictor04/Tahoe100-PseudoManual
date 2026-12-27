FROM: xref
TARGET FILE: tests/fixtures/comparisons_seed0.tsv
OWNER PACKAGE: comparisons
STATUS: applied in amend-r5
ROUND: 5 (amendment step after xref lands)
ITEM: 40-comparisons 8.1 `fixture_rows` (TESTS-130: "rewritten only by `python3 tests/test_comparisons.py
  --write-fixture`, reviewed in the delivery"); land repair 1 of xref
CHANGE: rewrite the fixture on the seed-0 data with every plug-in, xref's included (tests/synth_plants/xref.py:
  cc_shift, target_class, bracket_pair, 50-reference-xref 12.3): `python3 tests/test_comparisons.py
  --write-fixture` (TAHOEMAP_TEST_MEMORY_GB=6) once xref has landed, and review the diff in the comparisons
  delivery. Why: the fixture was written by the comparisons build before xref's plants were on finalized; its rows
  are statistics over the whole fixture (the gluco partners' set_tests_response rows, the NFE2L2 level_pairs rows,
  the m / log10_p_cut / n_q_lt counts of every family), and xref's plants change the counts of the wells of 5 drugs
  (and relabel one drug), so 49 planted rows and 11 family rows move although no comparisons code changed.
  Measured in the xref land repair (finalized 3dcbce1a merged with obj/xref, seed 0):
  - generator with `--plants core,tables,space,comparisons` (no xref plants), `tahoemap run --to comparisons`: the
    fixture table equals tests/fixtures/comparisons_seed0.tsv ("no difference");
  - generator with every plug-in (run_tests.py --seed 0): `test_comparisons::fixture_rows` FAIL; the table differs
    in the 9 set_tests_response rows (e.g. SYNTH0881|SYNTH0313 D 1.841 -> 1.861, T 14.45 -> 14.24, log10_q -6.366
    -> -6.607), the 40 level_pairs rows (e.g. NFE2L2|ME1 r 0.7994 -> 0.8481) and the families level_pairs|pairs
    (m 145116 -> 144682), set_tests_baseline|control, |lowcount, set_tests_response|control, |control_uncorrected,
    |lowcount, |lowcount_uncorrected, set_tests_selectivity|lowcount, |lowcount_uncorrected, |random,
    |random_uncorrected (m and cut; n_q_lt of set_tests_baseline|lowcount 99 -> 100): 60 of the 69 rows. On that
    run every other check of test_comparisons passes (planted_lowcount_set, planted_absent_sets,
    planted_level_pairs 30 of 40, random_controls included) except legacy_without_direction (request tables--1, as
    at the comparisons land); see the xref delivery, Land repair 1.
  The table the rewrite is expected to give (fixture_table on that run) is below. Note for the plan: every later
  package whose plants change counts (validate-genotype, reference) moves these rows again, so its land needs the
  same rewrite unless the check reads a run with the comparisons plants only.
TEST: `python3 tests/run_tests.py --seed 0`: `test_comparisons::fixture_rows` PASS ("69 fixture rows equal").
ANSWER: amend-r5: `python3 tests/test_comparisons.py --write-fixture` (TAHOEMAP_TEST_MEMORY_GB=6) on the seed-0 run of
  run_tests.py (every plug-in, xref's included): the written table equals the expected table below line for line
  (60 of 69 rows changed: 9 set_tests_response, 40 level_pairs, 11 family); `test_comparisons::fixture_rows` PASS
  (69 fixture rows equal). Diff reviewed in plan/deliveries/comparisons.md section 14.

Expected table (tab separated, as --write-fixture writes it):
```
file	keys	value	T	log10_p	log10_q
set_tests_response	SYNTH0881|SYNTH0313	1.861	14.24	-9.882	-6.607
set_tests_response	SYNTH0881|SYNTH0033	1.763	12.42	-8.615	-5.799
set_tests_response	SYNTH0881|SYNTH0706	1.13	10.24	-7.093	-4.356
set_tests_response	SYNTH0881|SYNTH0016	1.154	9.699	-6.717	-4.047
set_tests_response	SYNTH0881|SYNTH0166	1.375	13.07	-9.064	-6.026
set_tests_response	SYNTH0881|SYNTH0894	0.6634	8.135	-5.627	-3.015
set_tests_response	SYNTH0881|SYNTH0819	1.023	12.54	-8.701	-5.799
set_tests_response	SYNTH0881|SYNTH0905	1.357	14.15	-9.821	-6.607
set_tests_response	SYNTH0881|SYNTH0863	0.609	6.977	-4.819	-2.304
level_pairs	NFE2L2|SYNTH0956	0.9026	7.561	-5.368	-1.208
level_pairs	NFE2L2|SYNTH0239	0.9566	11.84	-7.585	-2.424
level_pairs	NFE2L2|SYNTH0037	0.9475	10.68	-7.058	-2.351
level_pairs	NFE2L2|PIR	0.9323	9.292	-6.358	-1.827
level_pairs	NFE2L2|SYNTH0370	0.947	10.63	-7.034	-2.351
level_pairs	NFE2L2|SYNTH0629	0.9102	7.923	-5.587	-1.33
level_pairs	NFE2L2|NQO1	0.9181	8.352	-5.838	-1.456
level_pairs	NFE2L2|SYNTH0940	0.9305	9.162	-6.288	-1.827
level_pairs	NFE2L2|SYNTH0745	0.8621	6.134	-4.432	-0.5347
level_pairs	NFE2L2|ME1	0.8481	5.771	-4.175	-0.413
level_pairs	NFE2L2|TXNRD1	0.9161	8.237	-5.772	-1.456
level_pairs	NFE2L2|SYNTH0917	0.8773	6.592	-4.745	-0.7311
level_pairs	NFE2L2|SYNTH0281	0.8719	6.421	-4.63	-0.6456
level_pairs	NFE2L2|AKR1C1	0.5606	2.141	-1.234	-0.0001635
level_pairs	NFE2L2|AKR1C2	0.7689	3.988	-2.664	-0.03998
level_pairs	NFE2L2|SYNTH0941	0.9043	7.637	-5.415	-1.208
level_pairs	NFE2L2|SYNTH0783	0.7942	4.713	-3.382	-0.2145
level_pairs	NFE2L2|ABCC3	0.8295	5.354	-3.871	-0.2836
level_pairs	NFE2L2|SYNTH0736	0.8259	5.282	-3.817	-0.2836
level_pairs	NFE2L2|SYNTH0043	0.8416	5.618	-4.065	-0.3357
level_pairs	NFE2L2|GCLC	0.8532	5.899	-4.267	-0.4451
level_pairs	NFE2L2|SYNTH0638	0.7964	4.747	-3.409	-0.2145
level_pairs	NFE2L2|SRXN1	0.7176	3.715	-2.578	-0.03998
level_pairs	NFE2L2|SYNTH0406	0.766	4.297	-3.052	-0.1135
level_pairs	NFE2L2|SYNTH0173	0.7547	4.148	-2.932	-0.09679
level_pairs	NFE2L2|SYNTH0133	0.787	4.599	-3.292	-0.1989
level_pairs	NFE2L2|SLC7A11	0.8842	6.825	-4.9	-0.8435
level_pairs	NFE2L2|SYNTH0937	0.7655	4.289	-3.046	-0.1135
level_pairs	NFE2L2|SYNTH0545	0.5584	2.427	-1.511	-0.0001635
level_pairs	NFE2L2|SYNTH0343	0.8672	6.28	-4.534	-0.5804
level_pairs	NFE2L2|AKR1B10	0.8149	5.069	-3.656	-0.2259
level_pairs	NFE2L2|OSGIN1	0.8516	5.859	-4.238	-0.4399
level_pairs	NFE2L2|G6PD	0.6416	3.016	-1.997	-0.00986
level_pairs	NFE2L2|HMOX1	0.8606	6.092	-4.403	-0.5347
level_pairs	NFE2L2|SYNTH0882	0.7402	3.969	-2.787	-0.07062
level_pairs	NFE2L2|SYNTH0304	-0.007684	-0.0277	-0.009503	-0.0001635
level_pairs	NFE2L2|SYNTH0020	0.7891	4.632	-3.318	-0.2022
level_pairs	NFE2L2|SYNTH0791	0.7792	4.482	-3.2	-0.1652
level_pairs	NFE2L2|SYNTH0752	0.6975	3.51	-2.408	-0.03206
level_pairs	NFE2L2|GCLM	0.7044	3.579	-2.466	-0.03998
family	level_dd|all	341298	-6.533	0	
family	level_dd|dd	341298	None	53	
family	level_pairs|pairs	144682	-5.368	10	
family	set_tests_baseline|control	7611	-4.881	0	
family	set_tests_baseline|lowcount	3448	-2.554	100	
family	set_tests_baseline|random	72900	-5.863	0	
family	set_tests_cells|lowcount	7358	-4.867	0	
family	set_tests_cells|lowcount_uncorrected	7358	-4.867	0	
family	set_tests_cells|random	16980	-5.23	0	
family	set_tests_cells|random_uncorrected	16980	-5.23	0	
family	set_tests_response|control	7611	-4.881	0	
family	set_tests_response|control_uncorrected	7611	-4.881	0	
family	set_tests_response|lowcount	3273	-4.819	10	
family	set_tests_response|lowcount_uncorrected	3273	-4.569	10	
family	set_tests_response|random	72206	-5.859	0	
family	set_tests_response|random_uncorrected	72206	-5.859	0	
family	set_tests_selectivity|lowcount	4446	-4.648	0	
family	set_tests_selectivity|lowcount_uncorrected	5330	-4.727	0	
family	set_tests_selectivity|random	10260	-5.011	0	
family	set_tests_selectivity|random_uncorrected	12300	-5.09	0	
```
