# AGENTS.md

This is a StartOS service-package repository — it builds a `.s9pk` for StartOS.

Develop it inside a StartOS packaging workspace created by `start-cli s9pk init-workspace`,
which provides the packaging guide and agent context one level up. If you're reading this in a
bare clone with no workspace, the full guide is at <https://docs.start9.com/packaging>.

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
- **Do not automatically delete archived documents.** The worker only needs MKCOL, PROPFIND, GET and non-overwriting MOVE. Never use an earlier file check or a WebDAV precondition alone as authority to delete a document.
- **Resource limits are not a security sandbox.** Preserve converter time, address-space, file-size and diagnostic limits, process-group cleanup and disk-streamed raster output. Do not claim the converter is isolated from credentials while it shares the worker's user and mounts.
- Run the full Python regression suite inside the package Docker image with no external network (see `UPDATING.md`), not just syntax checks. Use disposable files and a separate Nextcloud account for live queue tests; do not use a production print archive.
