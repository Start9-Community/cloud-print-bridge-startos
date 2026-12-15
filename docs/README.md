# Cloud Print Bridge

Cloud Print Bridge watches a folder in Nextcloud and prints supported files placed in its Inbox on an IPP network printer. It is a single Python worker with no interface of its own (run only one worker per queue): you interact with it entirely through the queue folders and its configuration file.

This is the reference for the application. If you are running it as a StartOS service, the quick-start is on the service's **Instructions** tab and the packaging details are in [`../README.md`](../README.md).

## Contents

- [How printing works](#how-printing-works)
- [The queue folders](#the-queue-folders)
- [Nextcloud connection recovery](#nextcloud-connection-recovery)
- [Supported file types](#supported-file-types)
- [Choosing pages from a PDF](#choosing-pages-from-a-pdf)
- [Finding your printer](#finding-your-printer)
- [Configuration reference](#configuration-reference)
- [Printer requirements](#printer-requirements)
- [Limits](#limits)
- [When a job fails](#when-a-job-fails)
- [Running it outside StartOS](#running-it-outside-startos)

## How printing works

Every file takes the same route, whatever it started as:

```
source file → PDF → PWG Raster → IPP Create-Job + Send-Document
```

Office and OpenDocument files are converted to PDF by LibreOffice; plain text and images are laid out into a PDF by ReportLab; PDFs are already there. Ghostscript then rasterizes that PDF at 600 dpi onto the paper size you configured, and the result is streamed to the printer.

Because everything converges on one path, your paper size, colour mode, duplex setting and copy count apply to every file type equally. Conversion happens entirely on your own machine — no file is sent anywhere except to your printer.

The worker takes **one job per cycle** and sleeps for the configured polling interval after processing and maintenance. Actual time between Inbox checks also depends on the work performed.

## The queue folders

Cloud Print Bridge creates and owns this tree in the Nextcloud account you configure:

```text
Cloud Print/
├── Inbox/        you put files here
├── Processing/   the job currently being printed
├── Printed/      accepted by the printer, not guaranteed physical output
└── Failed/       everything else
```

A file moves `Inbox → Processing` the moment it is claimed, which is what stops two cycles picking up the same file. It then lands in `Printed` or `Failed`. Cloud Print Bridge never clears these folders. Review and remove files in Nextcloud when you no longer need them.

**Reprinting the same filename is fine, however often you do it.** If `Printed/invoice.pdf` is already there, the next one lands beside it as `Printed/invoice (2026-08-28 141530).pdf` — the time it finished. Moves never overwrite an existing destination. Timestamped names support recurring reports without a growing counter; the collision retry limit is finite. If archiving cannot finish, the file remains in `Processing`.

Anything sitting in `Processing` when the worker starts or recovers from a queue outage is treated as an interrupted job: it is moved to `Failed` without printing again, because there is no way to know how much of it reached the printer.

Subfolders are ignored. Only files directly in `Inbox` are printed, and a folder whose name happens to end in `.pdf` is left alone.

## Nextcloud connection recovery

When a queue operation fails because Nextcloud is unavailable or limiting requests, the worker clears its readiness marker. It logs the operation, HTTP status or error type, and the wait before checking again. During that wait it still reads local configuration, but sends no WebDAV requests. The StartOS health check tests only the marker.

| Failure | Initial wait | Maximum local backoff |
| --- | ---: | ---: |
| HTTP 429 (too many requests) | 1 minute | 30 minutes |
| HTTP 401 (sign-in failed) or 403 (queue access denied) | 5 minutes | 30 minutes |
| Other queue outages, including connection failures and server errors | 15 seconds | 5 minutes |

Consecutive failures double the local wait up to the applicable limit. A complete successful poll resets it. The actual wait is the longest of the local backoff, the configured polling interval and a valid `Retry-After` delay. The worker accepts seconds or an HTTP date and caps the server hint at 24 hours. The timer is in memory; leave the service running rather than repeatedly restarting it.

For a 401, verify the username and dedicated Nextcloud app password. For a 403, check WebDAV and folder permissions. A corrected queue configuration can end an authentication or permission wait early unless the server specified a delay. It does not cancel a 429 wait.

On recovery the worker checks the folders and handles interrupted jobs before looking for new work. It does not replay a print submission.

## Supported file types

| Kind | Extensions | Converted by |
| --- | --- | --- |
| PDF | `.pdf` | — (already a PDF) |
| Plain text | `.txt` | ReportLab |
| Images | `.jpg` `.jpeg` `.png` `.bmp` `.tif` `.tiff` `.webp` | Pillow + ReportLab |
| Word processing | `.doc` `.docx` `.odt` `.rtf` | LibreOffice |
| Spreadsheets | `.xls` `.xlsx` `.ods` | LibreOffice |
| Presentations | `.ppt` `.pptx` `.odp` | LibreOffice |

A file with any other extension is left in `Inbox` untouched. Extensions are matched case-insensitively.

**Text files** are rendered in DejaVu Sans Mono at 10 pt with 12 pt line spacing and half-inch margins. Tabs expand to four spaces, long lines wrap at the character that no longer fits, and a form feed (`\f`) starts a new page. The file is read as UTF-8 (a byte-order mark is fine) and falls back to Windows-1252.

**Images** are scaled to fit the page with their aspect ratio intact and centred, with a quarter-inch margin. Every frame of a multi-page TIFF becomes its own page.

**Office documents** are converted by headless LibreOffice, so fidelity is LibreOffice's — a document using fonts that are not installed will be substituted.

## Choosing pages from a PDF

Put the page selection in the filename:

```text
Report [pages=8].pdf              one page
Report [pages=3-4].pdf            a range
Report [pages=1-3,8,12-15].pdf    several
```

The rules:

- Page numbers start at 1.
- Ranges must ascend (`3-4`, never `4-3`).
- Selections must ascend across the whole list and must not overlap or repeat a page.
- Every page must exist in the document.
- One directive per filename.

Anything else fails the job rather than guessing — including a directive that was started but not closed, so a typo never silently prints all 200 pages. The filename keeps the directive when the file moves to `Printed`.

This applies to files that arrive as PDFs. A `.docx` converted into a PDF cannot be page-selected, because the directive is read from the name before conversion.

## Finding your printer

There are two ways to point Cloud Print Bridge at a printer.

**By address.** Set `printerMode` to `manual` and give `printerUrl` the printer's IPP address, for example `ipp://192.168.1.50/ipp/print`. Simplest, and right whenever the printer has a static address or a DHCP reservation. If the address changes, printing stops until you update it.

**By UUID.** Set `printerMode` to `uuid-discovery` and give both `printerUuid` and `printerDiscoveryCidr`. Printers that advertise a stable UUID can be found again by that UUID after their address moves. It queries the cached or configured address to verify its UUID first and searches when neither address matches.

Discovery opens a TCP connection to port 631 on every address in the ranges you give — 64 at a time, with a 0.75 s connect timeout — and asks whatever answers for its identity, trying the `/ipp/print` path before `/ipp`. It only searches IPv4, and refuses more than 4096 addresses in total, so keep the ranges tight: a `/24` is 254 addresses and takes a few seconds.

## Configuration reference

The worker reads `/data/config.json` at the start of every cycle, so a change takes effect on the next one without a restart.

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `nextcloudUsername` | string | `""` | The Nextcloud account holding the queue folders. Required. |
| `nextcloudAppPassword` | string | `""` | An app password for that account. Required. |
| `printerMode` | `manual` \| `uuid-discovery` | `manual` | How the printer is located. |
| `printerUrl` | string | `""` | `ipp://` or `ipps://` address. Required in `manual` mode; a first-try shortcut in `uuid-discovery`. |
| `printerDiscoveryCidr` | string | `""` | IPv4 networks to search, separated by commas, semicolons or spaces. Required in `uuid-discovery`. |
| `printerUuid` | string | `""` | The printer's permanent UUID. Required in `uuid-discovery`. |
| `media` | see below | `na_letter_8.5x11in` | Paper size every job is rendered onto. |
| `colorMode` | `color` \| `monochrome` | `color` | Colour or greyscale. |
| `sides` | `one-sided` \| `two-sided-long-edge` \| `two-sided-short-edge` | `one-sided` | Duplex, if the printer supports it. |
| `copies` | 1–99 | `1` | Each copy is submitted as its own print job, for printer compatibility. |
| `pollSeconds` | 5–3600 | `30` | How often the Inbox is checked. |

Paper sizes: `na_letter_8.5x11in`, `iso_a4_210x297mm`, `na_legal_8.5x14in`, `na_executive_7.25x10.5in`, `iso_a5_148x210mm`, `iso_a6_105x148mm`, `iso_b5_176x250mm`.

Use an app password rather than the account's own password: it can be revoked on its own, and it is what a WebDAV client is meant to authenticate with.

## Printer requirements

The printer must speak IPP and accept **PWG Raster** (`image/pwg-raster`) through `Create-Job` and `Send-Document`. That is what AirPrint and IPP Everywhere printers advertise, which covers most network printers made in the last decade. A printer that only accepts its manufacturer's own language — PCL, PostScript, a vendor raster format — will reject the job.

Pages are rasterized at 600 × 600 dpi; the printer's advertised resolution is not queried. Colour is sent as 8-bit sRGB and greyscale as 8-bit grey.

`ipps://` addresses are verified against the system trust store. A printer with an untrusted self-signed certificate may be reachable over `ipp://` if it supports that protocol, but IPP over plain HTTP does not encrypt print data. Use a trusted network or a certificate the service trusts.

## Limits

| Limit | Value | What happens past it |
| --- | --- | --- |
| Source file size | 100 MiB | Rejected before download completes |
| PDF pages | 200 | Job fails without printing |
| Generated intermediate PDF | Less than 256 MiB | Job fails without printing |
| Rasterized output | Less than 2 GiB | Job fails without printing |
| Converter address space | 1.5 GiB per process, or a lower inherited limit | Converter may fail; job is not printed |
| Converter diagnostics | 64 KiB per output stream | Conversion stops; job is not printed |
| Conversion time | 180 s per step (30 s for a PDF page-count check) | Job fails without printing |
| Discovery addresses | 4096 | Discovery refuses to start |
| WebDAV queue listing | 16 MiB | Queue check fails |
| IPP response | 1 MiB | Response rejected |

The raster is the one worth knowing about: a page of dense colour artwork is around 28 MiB at 600 dpi, while an ordinary page of text is about 1 MiB, so the ceiling is generous for documents and deliberately tight for large photographic jobs.

Pillow and ReportLab run in a separate short-lived Python process for image and text rendering. All converter processes receive a minimal environment, a file-size limit, a virtual-address-space limit and bounded diagnostic output; the worker terminates their process group at the end of each conversion or on failure. These are per-process/per-file limits, not guarantees about total container RAM or temporary disk usage. Large but otherwise valid documents can exceed them. Split the source into smaller jobs if necessary. The converters still run under the worker's unprivileged user and are not a separate credential or network security boundary. Only submit documents from sources you trust.

## When a job fails

Before sending Create-Job, the worker retries transient connection failures up to twice, waiting 5 and 10 seconds. Connection attempts use a 30-second socket timeout. UUID mode re-resolves the printer before retrying; failed printer resolution does not trigger repeated network scans. Once Create-Job may have reached the printer, the worker does not automatically repeat it. After a lost Send-Document response, recovery checks the original IPP job rather than resending the document. Recovery requires a fully transmitted raster and a completed state with an explicit clean outcome. A job forwarded to a device with no status, or one whose completion reason is missing, cannot confirm recovery. A normal successful Send-Document reply still counts as acceptance, not proof that paper has physically come out.

A failed job is normally moved to `Failed` and is **never reprinted automatically**. If the final WebDAV move fails it may remain in `Processing`. Confirm physical output before manually requeuing any job, and do not interfere with an active job.

The log distinguishes two kinds of failure, and the difference matters:

- **Definite** — nothing was printed. A claimed document that would not convert, an invalid page selection or a definite failure before document submission. Unsupported extensions are normally left in Inbox.
- **Unconfirmed** — a submission or its response could not be verified, or not all requested copies were confirmed. The log says so explicitly, and warns that some pages or copies may already have come out. Check the paper before you retry.

Because copies are separate print jobs, a printer fault partway through a multi-copy job can leave earlier copies already accepted or printed. That is reported as unconfirmed.

## Running it outside StartOS

The worker is an ordinary Python program. It needs Python 3, Pillow, ReportLab, Ghostscript and — for Office documents — LibreOffice; the `Dockerfile` at the repository root is the reference environment.

It reads the configuration file and two environment variables:

| | |
| --- | --- |
| `/data/config.json` | The settings above. Read-only as far as the worker is concerned. |
| `NEXTCLOUD_BRIDGE_ADDRESS` | Where Nextcloud is, as `host:port` or a full URL. |
| `NEXTCLOUD_HOST_HEADER` | The hostname to send as the HTTP `Host` header. |

The last one exists because Nextcloud rejects any request whose `Host` is not one of its `trusted_domains`, and the address you reach it on internally usually is not one. Set it to a hostname Nextcloud already trusts.

While it is running, the worker keeps `/tmp/cloud-print-bridge.ready` present after successful queue preparation and Inbox checks, and clears it when a queue check fails. During a long print, connectivity is checked again on the next poll. It needs no privileges: give it read access to the configuration, a writable `/tmp`, and outbound network access.

Start it with `python3 app/worker.py`. It logs to standard output and runs until stopped.

Printer discovery is also available on its own, which is what the StartOS action calls:

```console
$ python3 app/discover_printers.py 192.168.1.0/24
[{"name":"Office Laser","model":"…","info":"…","uuid":"urn:uuid:…","uri":"ipp://192.168.1.50:631/ipp/print","host":"192.168.1.50"}]
```

It writes JSON to standard output and needs no configuration file.
