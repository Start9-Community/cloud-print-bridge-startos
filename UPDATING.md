# Updating Cloud Print Bridge

Cloud Print Bridge is developed in this repository together with its StartOS packaging. There is no separately versioned application repository, Docker image or git submodule.

## Versioning

The StartOS ExVer version is `MAJOR.MINOR.PATCH:REVISION`, defined in `startos/versions/current.ts`. The first three numbers describe the Cloud Print Bridge application; the last is the StartOS packaging revision.

- Application bug fixes and compatible reliability improvements normally increment PATCH; new compatible features increment MINOR. Reset REVISION to 0 on an application version change.
- Packaging-only updates that affect the installed package increment REVISION without changing the application version.
- Repository-only documentation or CI changes that do not affect the delivered package do not require a package version bump.
- Before 1.0, use these conventions as a project policy. Version 1.0 marks a stable documented compatibility contract, not the absence of all bugs. After 1.0, incompatible changes to that contract require a new major version. The contract includes the queue layout, supported settings, filename directives and upgrade behavior.

Examples: `0.6.1:0` (application bug fix), `0.7.0:0` (new retention feature), `0.7.0:1` (packaging-only revision).

## Preparing a release

For revision `0.7.0:1`, use SDK 5.0.1 and a compatible Start CLI 3.x or later. Verify the generated manifest requires StartOS 0.4.3 or newer. Preserve the existing Python configuration schema: unconfigured required text prefills are omitted (`undefined`), optional text fields use `null`, and empty optional strings in the worker's JSON file remain strings. Do not migrate or replace the retention ledger for a packaging-only upgrade.

1. Start from the current Start9 Community source and use a separate development branch. Consult the packaging recipe index referenced in `AGENTS.md`.
2. Update the version and all localized release notes in `startos/versions/current.ts`. Add a historical version node only when a migration requires one. Preserve existing configuration defaults and verify upgrade and restore behavior when storage or configuration changes.
3. Keep `README.md`, `instructions.md`, `docs/README.md`, marketplace descriptions, translations and third-party notices accurate. Check the actual runtime dependency inventory for each architecture; do not silently update dependencies or claim that an unaudited image has been audited.
4. Install the committed npm dependency set (`npm ci` when the lockfile changes), validate TypeScript and run the complete application test suite. For example, from the package root:

   ```bash
   python3 -m py_compile app/*.py
   ./node_modules/.bin/tsc --noEmit
   docker build --platform linux/amd64 -t cloud-print-bridge-test:local .
   docker run --rm --network none --read-only --tmpfs /tmp \
       -v "$PWD:/repo:ro" -w /repo \
       -e PYTHONDONTWRITEBYTECODE=1 --entrypoint python3 \
       cloud-print-bridge-test:local -m unittest discover -s tests -v
   ```

5. Build both supported architectures (`make x86`, `make arm`); verify the resulting version, architecture and source revision. An ARM cross-build requires working emulation or a native ARM builder.
6. For changes that delete data, use a dedicated test account and disposable documents to verify actual WebDAV behavior, retention defaults, conditional deletion, and restore safety. Test the StartOS startup and upgrade paths and physical printing as appropriate; automated tests do not replace these checks.
7. Submit the changes to the Start9 Community repository for review. Include actual test results and outstanding limitations in the PR description. Follow the Community beta and promotion process; do not independently publish a tag to bypass the registry review workflow.

StartOS release tags replace the colon with an underscore, e.g. `0.7.0:0` becomes `v0.7.0_0`. Synchronize the accepted source after merge and preserve the release history.

## Runtime base image maintenance

The Dockerfile pins the official Python base image by its
multi-architecture manifest digest. During each release's
dependency review, check for a newer supported Python base
image, review its security updates, and deliberately refresh
the digest when appropriate.

Rebuild and test both architectures, then inspect the runtime
inside the final .s9pk packages. Do not rely solely on the
versions reported by separately built audit images.
