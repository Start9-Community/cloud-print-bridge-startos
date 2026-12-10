# AGENTS.md

This is a StartOS service-package repository — it builds a `.s9pk` for StartOS.

Develop it inside a StartOS packaging workspace created by `start-cli s9pk init-workspace`,
which provides the packaging guide and agent context one level up. If you're reading this in a
bare clone with no workspace, the full guide is at <https://docs.start9.com/packaging>.

**Start every task at the recipe index** — `../start-technologies/projects/start-sdk/docs/src/recipes.md`
(or <https://docs.start9.com/packaging/recipes.html>). It maps an intent ("prompt the user to create
admin credentials", "expose a web UI") to the constructs, the reference pages, and a named production
package to copy. Find the recipe before you read this package's neighbours: a package you reach by
grepping may be non-conformant, and the recipe outranks it.

Freshly scaffolded? Work the
[New Package Checklist](../start-technologies/projects/start-sdk/docs/src/new-package-checklist.md)
(or <https://docs.start9.com/packaging/new-package-checklist.html>) from top to bottom. It is a
guide page, not a file in this repo — read it, don't copy it in.

Keep `README.md` (technical reference for an AI support or administering agent) and
`instructions.md` (end-user docs) in sync with your changes. This file restates neither:
whoever changes the package has both, so it carries only what they don't — repo mechanics,
a change that looks right and is not, where the next thing gets added, a naming trap, a
build or test invocation particular to this repo.

**Fix a defect you spot rather than reporting it** — you have the package open and the
context to be sure. File **a GitHub issue on this repo** only when the call isn't yours to
make: you can't pin the cause down, two defensible fixes exist, or it's too large to ride on
the work in hand. An open issue is a report, not a queue — implement one when you're asked
to or when it's labelled `Approved`, then close it with `Closes #<n>`.

Don't record work in the repo instead: no `TODO.md`, no `NOTES.md`, no `PLAN.md`. What you
verified, tried, and decided belongs in the commit message and the PR body.

## This repo

- **A behavior change in `app/` is an application change**: it needs a new upstream version, not just a
  downstream revision (see `UPDATING.md`), and usually lands in `docs/README.md`, the application's own
  reference, which `instructions.md` links to.
- **Route a new input format to PDF.** Every format converges on one print path (source → PDF → PWG Raster →
  IPP Create-Job/Send-Document); a second path is how the configured paper size, colour mode, duplex and copy
  count stop applying to some of them.
- **Never hold the raster in memory.** One 600-dpi sRGB Letter page is ~100 MB before PWG's line encoding.
- **`Overwrite: F` on the Inbox→Processing MOVE is what makes claiming a job atomic** — don't relax it to
  resolve a name collision. `finalize_job` retries under a timestamped name instead — a counter
  would run out on a recurring report.

- **Preserve the IPP submission boundary.** Retry only a confirmed transient connection failure before Create-Job is sent. Never resubmit a document after an uncertain send; recover by checking the original job, requiring full transmission and clean completion when the acknowledgement is lost.
- **Retention fails closed.** Only tracked, unchanged direct files in Printed are eligible. Preserve the file ID, strong ETag, size, archive time, account scope, persistent guard and restore generation checks; never fall back to an unconditional DELETE or guess a print date from a filename or modification time.
- **Resource limits are not a security sandbox.** Preserve converter time, address-space, file-size and diagnostic limits, process-group cleanup and disk-streamed raster output. Do not claim the converter is isolated from credentials while it shares the worker's user and mounts.
- Run the full Python regression suite inside the package Docker image with no external network (see `UPDATING.md`), not just syntax checks. Use disposable files and a separate Nextcloud account for live deletion tests; do not use a production print archive.
