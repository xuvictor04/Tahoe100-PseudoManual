export const meta = {
  name: 'objectivity-plan-implement',
  description: 'Implement objectivity-plan packages round by round: build in worktrees, independent review, fix, land on finalized and push, amendments',
  phases: [
    { title: 'Build', detail: 'one agent per package in its own worktree' },
    { title: 'Review', detail: 'independent rules and correctness review' },
    { title: 'Fix', detail: 'answer every review finding' },
    { title: 'Land', detail: 'squash into finalized, fast checks, push' },
    { title: 'Amend', detail: 'apply open requests to landed packages, push' },
  ],
}

const MAIN = '/home/user/Tahoe100-PseudoManual'
const S = args.scratch  // scratch folder of this session (worktrees, work folders, review scratch)
const ATTR = args.attr  // the commit attribution lines this session must end every commit with

const rounds = args.rounds
const landed = (args.landed_before || []).slice()
log(`Landed before this run: ${landed.join(', ') || 'none'}`)

const COMMON = `Repository: ${MAIN} (branch finalized, Python package tahoemap). The objectivity plan converts the suite so its
outputs are objective and as raw as possible. Binding material, committed in the repository: plan/brief.md (the user's
requests verbatim, decisions D1-D5, rules A1-A6, lessons of a lost first attempt), plan/spec/ (the spec: 01-contract.md,
area files, packages.json, and one reading file per package in plan/spec/read/<package>.md).
General rules:
- No model or model-vendor names (the patterns MODEL_NAME_PATTERNS of tests/test_contract.py) in code, docs or
  outputs; the Tahoe metadata column name 'gpt-notes-approval' may appear where code names it to leave it out. No API
  keys anywhere; never call any model vendor's API.
- Python lines <= 120 characters; Python 3.10+; Windows-safe (close memory maps before rename/delete; normcase paths).
- If the Write tool is refused, write files with Bash heredocs.
- Never push any branch other than finalized. Never force-push. Pushes of package work happen only through
  ${MAIN}/plan/tools/wip_save.sh <package> (contract 8.1 step 3) and through the land and amend steps.
- Saving work: the package notes file is ${MAIN}/plan/notes/<package>.md in the MAIN checkout (not in a worktree; never
  commit plan/notes in a worktree). Commit in your worktree after every milestone, then run
  bash ${MAIN}/plan/tools/wip_save.sh <package>  - after EVERY commit, and at least every 20 minutes of work (check with
  'date'; commit work in progress to make that possible). Push as much as possible: losses must be minimal.
  It bundles finalized..obj/<package> into plan/wip/, commits it with the notes on finalized and pushes.
  The container can be replaced at any time; anything not saved this way is lost.
- Machine: 4 CPUs, 15 GB memory, no swap, shared with one other builder. Run every test and pipeline with
  TAHOEMAP_TEST_MEMORY_GB=6 in the environment and --memory-gb 6 where a command takes it (contract 8.2).
- Long runs: keep logs under the work folder; container restarts kill background processes, so record progress in your
  notes file and save often.`

const PKG_SCHEMA = {
  type: 'object',
  properties: {
    pkg: { type: 'string' },
    delivered: { type: 'boolean' },
    head: { type: 'string' },
    acceptance: { type: 'array', items: { type: 'object', properties: {
      check: { type: 'string' }, result: { type: 'string', enum: ['PASS', 'WARN', 'FAIL', 'DEFERRED'] }, numbers: { type: 'string' } },
      required: ['check', 'result', 'numbers'] } },
    deviations: { type: 'array', items: { type: 'string' } },
    cuts: { type: 'array', items: { type: 'string' } },
    requests_written: { type: 'array', items: { type: 'string' } },
    review_responses: { type: 'array', items: { type: 'string' } },
  },
  required: ['pkg', 'delivered', 'head', 'acceptance', 'deviations', 'cuts', 'requests_written'],
}

const REVIEW_SCHEMA = {
  type: 'object',
  properties: {
    pkg: { type: 'string' },
    findings: { type: 'array', items: { type: 'object', properties: {
      id: { type: 'string' }, severity: { type: 'string', enum: ['blocker', 'major', 'minor'] },
      where: { type: 'string' }, problem: { type: 'string' }, fix: { type: 'string' } },
      required: ['id', 'severity', 'where', 'problem', 'fix'] } },
    summary: { type: 'string' },
  },
  required: ['pkg', 'findings', 'summary'],
}

const LAND_SCHEMA = {
  type: 'object',
  properties: {
    pkg: { type: 'string' }, landed: { type: 'boolean' }, commit: { type: 'string' }, pushed: { type: 'boolean' },
    reason: { type: 'string' }, outside_owns: { type: 'array', items: { type: 'string' } },
    checks: { type: 'array', items: { type: 'object', properties: { cmd: { type: 'string' }, result: { type: 'string' } }, required: ['cmd', 'result'] } },
    open_requests_to_landed: { type: 'array', items: { type: 'string' } },
  },
  required: ['pkg', 'landed', 'commit', 'pushed', 'reason', 'outside_owns', 'checks', 'open_requests_to_landed'],
}

const AMEND_SCHEMA = {
  type: 'object',
  properties: {
    applied: { type: 'array', items: { type: 'string' } },
    rejected: { type: 'array', items: { type: 'string' } },
    landed: { type: 'boolean' }, commit: { type: 'string' }, pushed: { type: 'boolean' },
    checks: { type: 'array', items: { type: 'object', properties: { cmd: { type: 'string' }, result: { type: 'string' } }, required: ['cmd', 'result'] } },
    notes: { type: 'string' },
  },
  required: ['applied', 'rejected', 'landed', 'commit', 'pushed', 'checks', 'notes'],
}

function wt(pkg) { return `${S}/wt/${pkg}` }
function work(pkg) { return `${S}/work/${pkg}` }

function buildPrompt(pkg, roundNo, landedNow) {
  return `${COMMON}

THIS IS THE BUILD STEP for package '${pkg}' (round ${roundNo}). Landed on finalized already: ${landedNow.join(', ') || 'none'}.
Worktree WT=${wt(pkg)}, branch obj/${pkg}; work folder W=${work(pkg)} (synthetic data, runs, logs; create it).
Notes file NOTES=${MAIN}/plan/notes/${pkg}.md.
Setup (resume whenever possible):
- If WT exists: you are resuming; read NOTES, 'git -C WT log --oneline finalized..HEAD' and 'git -C WT status' first.
- Else if branch obj/${pkg} exists: git -C ${MAIN} worktree add WT obj/${pkg}; read NOTES.
- Else if ${MAIN}/plan/wip/${pkg}.bundle exists (saved by a lost container): git -C ${MAIN} fetch
  plan/wip/${pkg}.bundle obj/${pkg}:obj/${pkg}, then git -C ${MAIN} worktree add WT obj/${pkg}; read NOTES.
- Else: git -C ${MAIN} worktree add -b obj/${pkg} WT finalized.
Read in full: WT/plan/brief.md and WT/plan/spec/read/${pkg}.md (your reading file: your spec input, the sections you
implement, owned files, acceptance). Read 01-contract.md sections your reading file points to; where an area file and
the contract differ, the contract holds. Your entry in WT/plan/spec/packages.json lists owns, reads, acceptance.
Work:
1. Implement every item of your reading file in the files your package owns. Apply the open requests addressed to your
   package (${MAIN}/plan/requests/*.md and WT/plan/requests/*.md with 'OWNER PACKAGE: ${pkg}' and 'STATUS: open'); in
   WT set their STATUS line to 'applied in obj/${pkg}' or 'rejected: <reason>' and fill ANSWER.
2. A file another package owns must not change. If you need a change there, write a request
   WT/plan/requests/${pkg}--<n>.md in the format of contract 8.3. Keep working around it where possible.
3. Keep NOTES current: items done (by id), decisions, what is left, commands that pass with their counts. Commit in WT
   after each milestone (message 'obj/${pkg}: <what>'), then run wip_save.sh ${pkg} (see the saving rule).
4. Run the acceptance of contract section 9 and of your reading file (synthetic data via tests/make_synthetic_tahoe.py
   in W; invariance variants and inert modes up to your stage; contract checks; scale; static checks). Report numbers.
   A check that fails only because of another package's open request is reported as request-caused with the request
   name; a check that fails because a rule of the spec is not met by synthetic data (not a bug) as rule-caused.
5. Never tune a threshold to make a planted check pass; never remove, cap or hide anything to make a check pass.
6. Write WT/plan/deliveries/${pkg}.md (contract 8.4). Commit; run wip_save.sh ${pkg}. Do not touch ${MAIN}'s working
   tree except NOTES and through wip_save.sh.
Return the structured result (head = the commit hash of WT HEAD).`
}

function reviewPrompt(pkg, build) {
  return `${COMMON}

THIS IS AN INDEPENDENT REVIEW of package '${pkg}' built in worktree ${wt(pkg)} (branch obj/${pkg}, head ${build.head}).
Do not modify the worktree or ${MAIN} (except the notes file and wip_save.sh, below). Disk is limited: check df before
large runs and delete your own run folders when done with them. Scratch work under ${S}/review/${pkg}/ (copy outputs there; you may run the
suite from the worktree with --out/--work paths under your scratch folder).
Read plan/brief.md, plan/spec/read/${pkg}.md, contract sections 1, 8 and 9 (plan/spec/01-contract.md) and the delivery
plan/deliveries/${pkg}.md in the worktree, then the diff: git -C ${MAIN} diff finalized...obj/${pkg}.
Use TAHOEMAP_TEST_MEMORY_GB=6 for every run (another builder shares the machine).
Check:
- the user's rules: no interpretation words in any output, doc or docstring; nothing removed, capped without 'k of N'
  and a full list, or hidden; no number, row, order, seed or tie-break depends on a label, name pattern, annotation,
  curated list or file order; flags and flag thresholds touch only flag columns; every corrected value has its twin;
  AI-compiled lists off by default;
- spec conformance: every item of the reading file implemented as written (or a reasoned deviation);
- correctness: re-run the key checks yourself and recompute a sample of outputs from the inputs with your own code;
- scale: memory and disk at real size (brief section 2) and whether mem_need / disk_need are honest (measure peaks
  on synthetic data at two sizes and extrapolate); Windows hazards;
- the lessons of brief section 4 that apply.
Report only real problems, each with evidence (command and numbers) and the exact fix. Severity: blocker (breaks a user
rule or loses data), major (wrong numbers, fails at real size, breaks a later package), minor.
Also write the findings as Markdown to ${S}/review/${pkg}/review.md (one section per finding: id, severity, file and line,
rule, problem, the check that shows it, fix). The fix step copies it into the package as plan/reviews/${pkg}.md.
So the review survives a lost container: as you go (at least every 20 minutes) and at the end, append your findings so
far under a heading '## Independent review' to ${MAIN}/plan/notes/${pkg}.md and run
bash ${MAIN}/plan/tools/wip_save.sh ${pkg}  (it commits and pushes only that notes file and the package bundle).`
}

function fixPrompt(pkg, review) {
  const f = review.findings.map(x => `- ${x.id} (${x.severity}) at ${x.where}: ${x.problem}\n  Suggested fix: ${x.fix}`).join('\n')
  return `${COMMON}

THIS IS THE FIX STEP for package '${pkg}'. It was built and delivered (worktree ${wt(pkg)}, branch obj/${pkg}, notes
plan/notes/${pkg}.md, delivery plan/deliveries/${pkg}.md), then independently reviewed. Findings:
${f}
The review file is ${S}/review/${pkg}/review.md: copy it to ${wt(pkg)}/plan/reviews/${pkg}.md and answer every finding
there (contract 8.1 step 6: fixed, with the test; or rejected, with the reason and evidence).
For each finding: reproduce it first; fix it at the root in your owned files (or write a request if it is another
package's file), add a check that would have caught it, and re-run the affected acceptance checks. Update the delivery
(acceptance numbers, deviations, and a 'Review responses' section with one entry per finding) and NOTES
(${MAIN}/plan/notes/${pkg}.md); commit in the worktree and run wip_save.sh ${pkg} after each fix and at the end.
Return the structured result with review_responses filled (one per finding: id, fixed / not a problem, evidence).`
}

function landPrompt(pkg, build, roundNo, landedThisRound, landedNow) {
  return `${COMMON}

THIS IS THE LAND STEP for package '${pkg}' (round ${roundNo}; contract 8.1 step 7 and 8.5). Branch obj/${pkg} (worktree
${wt(pkg)}, head ${build.head}). Landed before it: ${landedNow.join(', ') || 'none'} (this round: ${landedThisRound.join(', ') || 'none'}).
Steps (if a step fails because of the package: report landed=false with the reason, leave ${MAIN} on finalized at its
previous commit with git -C ${MAIN} reset --hard HEAD after an unfinished squash, then run wip_save.sh ${pkg} so the
notes are pushed):
1. bash ${MAIN}/plan/tools/wip_save.sh ${pkg} (commits and pushes the latest notes and bundle). Then
   git -C ${MAIN} status --porcelain must be empty apart from untracked __pycache__ and the branch finalized; the
   worktree must be clean (commit leftovers there first with message 'obj/${pkg}: last changes').
2. git -C ${MAIN} diff --name-only finalized...obj/${pkg}: every path must match the package's owns list
   (plan/spec/packages.json; glob patterns allowed) or be plan/deliveries/${pkg}.md, plan/reviews/${pkg}.md or
   plan/requests/*.md. List any other path in outside_owns and do not land.
3. git -C ${MAIN} merge --squash obj/${pkg}; remove plan/wip/${pkg}.bundle with git rm (it is replaced by the land);
   python3 -m py_compile on every changed .py file.
4. Land checks of contract 8.5, from ${MAIN} with TAHOEMAP_TEST_MEMORY_GB=6 and work folders under ${work(pkg)}/land:
   test_contract --static; run_tests.py --seed 0; the package's own tests (its acceptance list in packages.json, the
   quick ones; scale and real-width runs are not repeated here); line length and the model-name check (judge every hit:
   only the dataset column 'gpt-notes-approval' where code names it to leave it out, and a check's own pattern list,
   are allowed); once docs has landed, tests/test_docs.py --regenerate and the generated_current check.
   A failure the delivery reports as request-caused or rule-caused, with the same numbers, does not block landing.
5. Commit in ${MAIN} with the message (exactly this shape):
Objectivity plan: ${pkg} package

<two to four lines: what the package does and its acceptance summary>

${ATTR}
6. git -C ${MAIN} push origin finalized (retry up to 4 times with 5, 10, 20, 40 s waits on network errors; if the remote
   has new commits, git -C ${MAIN} pull --no-rebase --no-edit origin finalized, re-run the quick checks, then push).
   Report pushed.
7. git -C ${MAIN} worktree remove --force ${wt(pkg)} (keep the branch). Remove untracked folders in ${MAIN} that hold
   only __pycache__ and belong to deleted packages' folders. Free the disk (the session's disk allowance is small):
   rm -rf ${work(pkg)} ${S}/review/${pkg} and this package's harness work folders under the temp folder
   (tahoemap_test_<hash of the removed worktree path>), once the push succeeded.
8. List the open requests (plan/requests/*.md, STATUS: open) whose OWNER PACKAGE has landed (including this one).`
}

function repairPrompt(pkg, ld, roundNo, landedNow, attempt) {
  const checks = (ld.checks || []).map(c => `- ${c.cmd}: ${c.result}`).join('\n')
  return `${COMMON}

THIS IS A REPAIR STEP (attempt ${attempt}) for package '${pkg}' (round ${roundNo}). Its land step stopped. Landed on
finalized now: ${landedNow.join(', ') || 'none'}. Worktree ${wt(pkg)} (branch obj/${pkg}); if it is gone, recreate it as in the
build step (branch, or ${MAIN}/plan/wip/${pkg}.bundle). NOTES=${MAIN}/plan/notes/${pkg}.md.
Why the land stopped:
${ld.reason}
Land checks as run:
${checks}
Paths outside the owns list: ${(ld.outside_owns || []).join(', ') || 'none'}
Do:
1. Read NOTES, the delivery and the review file (plan/reviews/${pkg}.md) in the worktree, and contract 8 and 9.
2. Bring the branch up to date: git -C ${wt(pkg)} merge --no-edit finalized (resolve conflicts; only your owned files
   and your plan files may change on your side).
3. Apply every open request addressed to ${pkg} (${MAIN}/plan/requests/*.md and the worktree's) and set its STATUS and
   ANSWER in the worktree. Move any change outside your owns list back out (write a request to the owner instead).
4. Fix each failing check at its root in your owned files. A failure caused by a landed package's file is filed as a
   request to that package (it is applied by the amendment step) and reported as request-caused with the same numbers;
   do not weaken a check to pass it.
5. Run the land checks of contract 8.5 and your acceptance from the worktree (TAHOEMAP_TEST_MEMORY_GB=6); update the
   delivery (acceptance numbers, a 'Land repair ${attempt}' section) and NOTES; commit; run wip_save.sh ${pkg}.
Return the structured result (head = the commit hash of the worktree HEAD; delivered=true when the land checks pass or
fail only for reported request-caused or rule-caused reasons).`
}

function amendPrompt(roundNo, landedNow) {
  return `${COMMON}

THIS IS THE AMENDMENT STEP after round ${roundNo}. Landed packages: ${landedNow.join(', ')}.
Find every request in ${MAIN}/plan/requests/*.md with 'STATUS: open' whose OWNER PACKAGE is a landed package. If there
are none, return applied=[], landed=false, commit='', pushed=false, notes 'no open requests'.
Otherwise: worktree ${S}/wt/amend-r${roundNo} on branch obj/amend-r${roundNo} from finalized (resume if it exists).
Apply each request as written to the owner's files (or a better change with the same effect; say so), or reject it
with the reason when it conflicts with the user's rules (plan/brief.md section 1) or the spec. Set each request's
STATUS line to 'applied in amend-r${roundNo}' or 'rejected: <reason>'. Re-run the checks of every landed package
whose files changed (their unit checks, and test_invariance / test_inert to the latest landed stage on synthetic data
seed 0), and the land checks of contract 8.5. Append a section to plan/deliveries/amendments.md (requests, changes,
checks with numbers). Commit in the amend worktree after each request; if it takes long, save with
wip_save.sh amend-r${roundNo}.
Land: ${MAIN} must be clean on finalized; git -C ${MAIN} merge --squash obj/amend-r${roundNo}; py_compile; the checks
again from ${MAIN}; commit with the message:
Objectivity plan: amendments after round ${roundNo}

<one line per applied request>

${ATTR}
Then push origin finalized (retries as usual; never force) and remove the worktree.`
}

const results = []
let stopped = null
for (const rd of rounds) {
  const roundNo = rd.no
  const lands = []
  const allBuilt = []
  log(`Round ${roundNo}: ${rd.waves.map(w => w.join(' + ')).join(' then ')}`)
  for (const pkgs of rd.waves) {
    const landedAtStart = landed.slice()
    const landOnly = args.land_only || {}
    const built = await pipeline(pkgs,
      async (pkg) => {
        if (landOnly[pkg]) return { pkg, delivered: true, head: landOnly[pkg], land_only: true, acceptance: [], deviations: [], cuts: [], requests_written: [] }
        let b = await agent(buildPrompt(pkg, roundNo, landedAtStart), { label: `build:${pkg}`, phase: 'Build', schema: PKG_SCHEMA })
        if (!b || !b.delivered) b = await agent(buildPrompt(pkg, roundNo, landedAtStart) + '\n\nA first build attempt did not deliver; resume from the worktree, the bundle and NOTES, and finish.', { label: `build2:${pkg}`, phase: 'Build', schema: PKG_SCHEMA })
        return b
      },
      async (b, pkg) => {
        if (!b || !b.delivered || b.land_only) return { build: b, review: null }
        const rv = await agent(reviewPrompt(pkg, b), { label: `review:${pkg}`, phase: 'Review', schema: REVIEW_SCHEMA, effort: 'high' })
        if (rv) log(`${pkg}: review ${rv.findings.filter(f => f.severity !== 'minor').length} blocker/major, ${rv.findings.filter(f => f.severity === 'minor').length} minor`)
        return { build: b, review: rv }
      },
      async (x, pkg) => {
        if (!x.build || !x.build.delivered || !x.review || x.review.findings.length === 0) return { ...x, fixed: x.build }
        const fx = await agent(fixPrompt(pkg, x.review), { label: `fix:${pkg}`, phase: 'Fix', schema: PKG_SCHEMA })
        return { ...x, fixed: fx || x.build }
      })
    for (let i = 0; i < pkgs.length; i++) {
      const pkg = pkgs[i]
      const x = built[i]
      allBuilt.push(x)
      if (!x || !x.fixed || !x.fixed.delivered) { lands.push({ pkg, landed: false, reason: 'not delivered' }); continue }
      let ld = await agent(landPrompt(pkg, x.fixed, roundNo, lands.filter(l => l.landed).map(l => l.pkg), landed.slice()), { label: `land:${pkg}`, phase: 'Land', schema: LAND_SCHEMA, effort: 'medium' })
      for (let attempt = 1; attempt <= 2 && ld && !ld.landed; attempt++) {
        log(`${pkg}: land stopped (${(ld.reason || '').slice(0, 160)}); repair ${attempt}`)
        const rp = await agent(repairPrompt(pkg, ld, roundNo, landed.slice(), attempt), { label: `repair${attempt}:${pkg}`, phase: 'Fix', schema: PKG_SCHEMA })
        if (!rp || !rp.delivered) break
        ld = await agent(landPrompt(pkg, rp, roundNo, lands.filter(l => l.landed).map(l => l.pkg), landed.slice()) + `\n\nThis is land attempt ${attempt + 1}, after repair ${attempt}.`, { label: `land${attempt + 1}:${pkg}`, phase: 'Land', schema: LAND_SCHEMA, effort: 'medium' })
      }
      lands.push(ld || { pkg, landed: false, reason: 'land agent returned nothing' })
      if (ld && ld.landed) { landed.push(pkg); log(`${pkg} landed at ${ld.commit} (pushed: ${ld.pushed})`) }
    }
    if (lands.some(l => !l.landed)) break
  }
  let amend = null
  if (lands.some(l => l.landed)) {
    amend = await agent(amendPrompt(roundNo, landed), { label: `amend:r${roundNo}`, phase: 'Amend', schema: AMEND_SCHEMA })
    if (amend) log(`amendments r${roundNo}: ${amend.applied.length} applied, ${amend.rejected.length} rejected (pushed: ${amend.pushed})`)
  }
  results.push({ round: roundNo, builds: allBuilt.map(x => x && x.fixed), reviews: allBuilt.map(x => x && x.review && { n: x.review.findings.length, summary: x.review.summary }), lands, amend })
  const notLanded = lands.filter(l => !l.landed).map(l => l.pkg)
  if (notLanded.length) { stopped = `round ${roundNo}: not landed: ${notLanded.join(', ')}`; log(stopped); break }
}
return { rounds: results, landed, stopped }
