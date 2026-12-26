# plan/

Working files of the objectivity plan (see `brief.md`): the spec (`spec/`), requests between packages
(`requests/`), deliveries (`deliveries/`), reviews (`reviews/`), build notes (`notes/`) and saved work in progress
(`wip/`: one git bundle per package being built, written by `tools/wip_save.sh`; restore with
`git fetch plan/wip/<package>.bundle obj/<package>:obj/<package>`). Committed and pushed as the work goes, so a
container change cannot lose it. Not read by any stage of the suite.

`tools/impl.js` is the orchestration script that runs the package rounds (build, independent review, fix, land,
amendments); `tools/impl_args.json` holds the arguments of its latest launch.
`tools/commit-msg` is a git hook that drops co-author lines from commit messages; `tools/wip_save.sh` installs it.
