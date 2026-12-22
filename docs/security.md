# Security Model

ResearchRadar assumes research interests, source lists, draft notes, and publishing credentials
are private. The repository protects credentials and public-output boundaries, but it is not an
encrypted document store.

## Secrets

Secrets are stored through the configured secret backend. The recommended local backend is macOS
Keychain via `keyring`. Secrets must not be written to repo files, scheduler metadata, logs,
prompts, or generated articles.

The App saves credentials in Keychain and stores only secret names in its JSON configuration.
Opening Settings or switching language/appearance does not read credential values. A task caches
successful reads only for that task. Different items and requesting executables can require
separate macOS approvals. Local signing has not established reliable authorization across updates;
rebuilding may prompt again even after **Always Allow**. Do not disable Keychain protections or
store plaintext keys to avoid prompts.

## Local Artifacts

Ordinary run artifacts are plaintext local files. This includes `article_draft.json`, source and
reading records, claims, review reports, rendered previews, source history, and scheduler state.
ResearchRadar creates new run, history, and schedule directories with owner-only permissions, but
it does not encrypt every artifact individually.

Use a private root, keep generated data out of Git, and enable FileVault when disk encryption is
required. Do not place a long-running root under a shared or temporary directory.

## Limited Encrypted State

Envelope encryption is used only where the relevant subsystem explicitly opts into encrypted
state, such as a cached WeChat access token. It is not a promise that all generated research files
are encrypted.

## Redaction

Errors written to progress, scheduler state, and publish-failure artifacts are redacted and
truncated. The privacy scanner checks tracked files for common secret patterns, local absolute
paths, access tokens, and private identifiers.

## Publishing Safety

Publishing commands are explicit. WeChat creates a draft for review, Archive publishing updates a
reviewed Git checkout, Zhihu produces a manual export, and private email sends only to the
configured address. ResearchRadar does not auto-publish, mass-send, manage mailing lists, or store
browser cookies for third-party publishing sites.

In the current source, email, WeChat, Archive and manual Zhihu export all reject App
single-paper drafts. A local partial daily preview does not produce a publication draft.
These are output restrictions, not offline inference: configured providers can receive
paper content, including text extracted from a local PDF.

In the App, delivery is disabled by default. Manual runs and retries do not send reports.
Starting with v0.9.0, emailing an eligible partial daily preview requires explicit confirmation
in the App. The preview remains ineligible for scheduled delivery and WeChat drafts.
For complete reports, a schedule can send automatically using its saved channels.
Review and save the schedule again when changing them.
**Email is an actual send**, not a draft. A WeChat draft is not a public publication. Channels keep
independent outcomes, and an unknown result requires checking the inbox or draft box before retrying.
An empty research outcome does not enqueue automatic delivery.

## macOS distribution

The App bundles Python but does not bundle Codex, credentials, reports, or user configuration.
Its JSON configuration and workspace are separate from the CLI's YAML configuration. Current local
builds use the development workspace; two copies of the same development App are not isolated user
profiles. Do not run them concurrently against that workspace.

The v0.7.0 through v0.9.0 Apps are locally signed, not notarized, and do not enable App Sandbox. Signature and package
checks do not establish downloaded/quarantined Gatekeeper acceptance. Do not disable Gatekeeper or
remove quarantine attributes to work around an unverified installer. Report reading disables
JavaScript and persistent WebView storage, restricts local resources to the selected run, and
hands user-clicked safe web links to the system browser. These controls are not a substitute for
operating-system sandboxing.

## License Hygiene

ResearchRadar uses [MITNC-1.0](../LICENSE). Third-party components retain their own licenses.
Local secrets, generated runs, source history, schedule state, token caches, and user preferences
are not publishable artifacts and remain gitignored.
