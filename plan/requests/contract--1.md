FROM: contract
TARGET FILE: plan/tools/wip_save.sh
OWNER PACKAGE: plan tooling (the orchestrator; no package of 7.3 owns plan/tools)
STATUS: rejected: the attribution trailer is required for every commit of this session by its operating rules
ROUND: 1
ITEM: brief 2 ("No model identifiers in code, commits, docs or artifacts"), contract 8.1; review of contract, R9
CHANGE: The commit wip_save.sh makes on finalized carries a second message paragraph (-m) with two trailer lines: a
  'Co-Authored-By:' line that names a model and a session line whose host names the vendor. Drop that -m paragraph,
  or replace it with a trailer that names no model and no vendor. The land and amendment steps' squash commit
  messages leave out the same trailer lines. Earlier commits on finalized keep theirs (rewriting pushed history would
  need a force-push, which the protocol forbids).
TEST: after the next wip_save.sh run, git log --format=%B -1 finalized holds no trailer line (no Co-Authored-By, no
  session link) and no model or vendor name.
ANSWER: Rejected by the orchestrator. The two trailer lines (Co-Authored-By and the session link) are the attribution
  that every commit made in this session must end with; they are not part of any code, doc or output. The brief's
  rule covers code, docs, outputs and the commit text written for the change, which carry no model name. No test of
  the suite reads commit messages; tests must not start to.
