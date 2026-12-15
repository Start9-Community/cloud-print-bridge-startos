# Cloud Print Bridge

## Documentation

- [Cloud Print Bridge reference](https://github.com/Start9-Community/cloud-print-bridge-startos/blob/main/docs/README.md) — the project's own documentation: every setting, the full page-selection syntax, printer requirements and limits.
- [Nextcloud app passwords](https://docs.nextcloud.com/server/latest/user_manual/en/session_management.html#managing-devices) — the upstream guide to creating the dedicated password you will enter below.

## What you get on StartOS

Cloud Print Bridge adds a **Cloud Print** folder to your Nextcloud, and prints supported files you drop into its Inbox.

Save a file into `Cloud Print/Inbox` from your phone, laptop, or the Nextcloud web page, and it comes out of your printer. Each claimed file moves through `Processing`, then normally into `Printed` or `Failed`. `Printed` means the printer accepted the job, not that physical output is guaranteed; `Failed` can include jobs that printed but could not be confirmed.

It handles PDFs, plain text, images (JPG, PNG, BMP, TIFF, WebP) and Office and OpenDocument files (DOC, DOCX, ODT, RTF, XLS, XLSX, ODS, PPT, PPTX, ODP) — converting each one on your server, never through an outside service.

There is no web page to open. Everything is done from Nextcloud and from the two actions under **Actions & Config**.

## Getting set up

This package revision requires StartOS 0.4.3 or later. Update StartOS through its official update interface before installing it on an older server.

Nextcloud must be installed and running first; StartOS will not start Cloud Print Bridge without it. Until you finish step 3, Cloud Print Bridge shows a setup prompt in place of its usual controls.

1. **Create a Nextcloud app password.** In Nextcloud, open your personal **Security** settings and create an app password named for Cloud Print Bridge. Copy it — Nextcloud shows it only once. Use this rather than your account password, so you can revoke it on its own later.

2. **Find your printer.** Open **Actions & Config** and run **Discover Printers**. Enter the network your printer is on — usually something like `192.168.1.0/24` — and it lists every printer that answers, with a UUID and an address you can copy.

   If you already know your printer's address and it will not change, you can skip this.

3. **Run Configure Cloud Print Bridge.** Enter your Nextcloud username and the app password from step 1, then choose how to reach the printer:

   - **Manual IPP URL** — paste the printer's address, for example `ipp://192.168.1.50/ipp/print`. Best when your printer has a fixed address or a DHCP reservation.
   - **Locate Printer by UUID** — paste the UUID from step 2 and the network to search. Cloud Print Bridge finds the printer again by UUID even after its address changes. You can also give an address here; it is tried first, before searching.

   Set the paper size, colour, one- or two-sided printing, and how many copies each job should produce, then save.

The **Cloud Print** folder and its `Inbox`, `Processing`, `Printed` and `Failed` subfolders appear in Nextcloud a moment later — Cloud Print Bridge creates them for you. Once they do, the **Print Queue** health check turns green and you are ready to print.

## Printing

Put a file in `Cloud Print/Inbox`. Cloud Print Bridge picks it up on its next check — every 30 seconds by default — moves it to `Processing`, prints it, and moves it to `Printed`. One file is printed at a time, so a batch drains one job per check.

Printing the same filename over and over is fine — a weekly report always exported as `weekly_transactions.pdf`, say. When a successful job’s name already exists in `Printed`, the bridge tries a timestamped filename instead of overwriting the earlier file.

### Automatic Printed folder cleanup

Open **Configure Cloud Print Bridge** and set **Printed File Retention** in days. `0` (the default) keeps files indefinitely; for example, `30` removes eligible files 30 days after the bridge successfully archived them in `Printed`.

Only unchanged files that Cloud Print Bridge has tracked since this release are eligible. Older files and manually added files without records are kept; the `Inbox`, `Processing` and `Failed` folders are never pruned. Enabling or shortening the setting can remove already eligible tracked files on the next check. Move files you want to keep outside `Printed` before they become eligible. Set the value to `0` to stop automatic cleanup; re-enabling uses the original recorded archive dates.

For a PDF printed using page selection, cleanup removes the whole source PDF, not just the selected pages. Restoring a Cloud Print Bridge backup disables cleanup and protects files tracked before the restore. If restoring Nextcloud alone, disable cleanup beforehand and leave it off until old retention history has been invalidated (contact the maintainer for a safe reset if needed). `Printed` means the printer accepted the job, not a guarantee of physical output.

Nextcloud handles the deletion normally, so files may remain in its Deleted Files area until Nextcloud removes them. If the trash bin is disabled, deletion may be permanent. Cloud Print Bridge never empties the trash bin, and the amount removed from `Printed` is not necessarily the amount of disk space immediately freed.

### Printing only some pages of a PDF

Add a page directive to the filename:

```text
Report [pages=8].pdf
Report [pages=3-4].pdf
Report [pages=1-3,8,12-15].pdf
```

Pages must ascend and must exist in the document; an invalid directive fails the job rather than printing the whole thing. The [reference](https://github.com/Start9-Community/cloud-print-bridge-startos/blob/main/docs/README.md#choosing-pages-from-a-pdf) has the exact rules.

This works on files that are already PDFs, not on Office documents converted into one.

### When a job fails

If the printer temporarily cannot be reached, Cloud Print Bridge automatically retries connection failures before submitting a print job. It never automatically resubmits a job whose printing outcome is uncertain.

A job that fails is normally moved to `Failed` and is **never reprinted automatically**. If the printer stopped partway, or its acknowledgement was lost, some or all pages may already be out. Check the physical output and logs before moving a file back to `Inbox`. If a final move fails, the file can remain in `Processing`; do not move it while the worker is still handling it.

When the service starts or reconnects to Nextcloud, it treats jobs left in `Processing` as interrupted. It moves them to `Failed` without printing them again. Check the printer before trying again, even if the file is in `Failed`.

## Actions

### Configure Cloud Print Bridge

Sets your Nextcloud account, your printer, how jobs are printed, and optional Printed file retention. Run it again any time — a change takes effect on the next check, without interrupting a job that is already printing.

### Discover Printers

Searches the networks you give it for printers and shows each one's name, permanent UUID and address, ready to copy. It changes nothing and prints nothing, so it is safe to run whenever you need it. A single `/24` network takes a few seconds.

## Troubleshooting

### The Print Queue check is red

Check that Nextcloud is running, then look for the HTTP code in the Cloud Print Bridge service log:

- **429 — Too many requests:** Leave the service running. The log shows how long it will wait before checking again. Repeated restarts can prolong the problem.
- **401 — Sign-in failed:** Check the Nextcloud username in **Configure Cloud Print Bridge**. Use a dedicated app password from that account’s **Personal settings → Security**, not the password you use to sign in on the website.
- **403 — Access denied:** Check that the account can use WebDAV and has permission to create folders and move files in the queue.

The check turns green when the queue is accessible again. It does not test the printer.

### A file stays in Inbox

Check that the file type is one of the supported ones, and look at the log. A file with an unsupported extension is left where it is. A conflicting filename in `Processing` or a retention metadata storage error can also prevent claiming a job. Review the log and physical output before moving any file from `Processing`.

### A file goes to Failed

The log entries around the job say why: an invalid page directive, a document that would not convert, a printer that could not be reached, or a print whose outcome could not be confirmed. Large or complex documents can also exceed conversion resource limits even when the source file is under 100 MiB; try splitting the document. Only submit documents from sources you trust. See the [limits](https://github.com/Start9-Community/cloud-print-bridge-startos/blob/main/docs/README.md#limits).

### Discover Printers finds nothing

Check that the printer is switched on, that the network you entered is the one it is on, and that your StartOS server can reach it. Printers must speak IPP on port 631, which most network printers made in the last decade do.

### The printer is found but the job fails

Cloud Print Bridge sends PWG Raster, the format used by AirPrint and IPP Everywhere. A printer that only understands its manufacturer's own format will reject the job — see [printer requirements](https://github.com/Start9-Community/cloud-print-bridge-startos/blob/main/docs/README.md#printer-requirements). `ipps://` requires a certificate trusted by the service. If your printer supports only an untrusted self-signed certificate, `ipp://` may work on a trusted network, but it does not encrypt your print data.
