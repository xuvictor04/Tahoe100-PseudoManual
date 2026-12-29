# Notes: explorer-app (round 8, build step)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/explorer-app (branch obj/explorer-app from finalized 50458251).
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/explorer-app.

## Status
- 2026-12-29 08:55 UTC: started fresh (no worktree, branch or bundle existed). No open requests addressed to explorer-app.
- Tooling: node 22 at /opt/node22/bin/node; google-chrome at /usr/bin/google-chrome; `pip install playwright` done
  (python package only; launch with executable_path=/usr/bin/google-chrome, the bundled browser is absent).

## Plan
1. Fixture OUT from explorer-data (run_tests --seed 0 or test_explorer_rules fixture) in the work folder.
2. Rewrite the pages (tahoemap/explorer_app/js/*.js, index.html, app.css) for the explorer-data layout (d/paths.js,
   d/volumes.js, d/hosts.js, d/core.js, d/flags.js, d/keys.js, d/docs.js, d/files.js, parts by source path).
3. tahoemap/schema_parts/explorer_app.py (marker), tests/test_explorer_app.py, tests/retire/explorer-app.txt,
   docs/explorer.md.
4. Acceptance; delivery.

## Done

## Left
