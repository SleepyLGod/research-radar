# macOS App Guide

[简体中文](macos-app.zh-CN.md) · [Project README](../README.md)

ResearchRadar lives in your Mac's menu bar. It finds papers, reads full texts, checks evidence,
and lets you read the report without using the terminal.
For your first run, **make one local report. Set up delivery and scheduling later.**

**[v0.3.0b1 Pre-release](https://github.com/SleepyLGod/research-radar/releases/tag/v0.3.0b1)
was published on 2026-10-25** for **macOS 26 on Apple Silicon (arm64)**.
It is a locally signed beta, not a stable or Apple-notarized installer.

The final `ResearchRadar-v0.3.0b1-macos26-arm64.dmg` was built from merged `main` commit `e1eca67`.
The App and bundled engine use full version `0.3.0b1`; App short version is `0.3.0`, build `2`.
Package/signature, dependency, privacy and read-only image checks passed. An isolated copy launched
through the normal system App entrypoint, opened an existing Chinese report and exited without
App-owned helpers. Old versions, normal configuration and report bytes were preserved.
Final packaging used no research, live provider check or delivery and was not a new resource benchmark.

Direct Finder launch and downloaded/quarantined Gatekeeper acceptance remain unverified;
macOS may block the beta. Bounded English/Chinese keyboard acceptance passed. VoiceOver,
multi-display and remaining accessibility-display checks are deferred, not passed.
Earlier real npm Codex verification reused two cached readings and produced a Chinese report
with 85 publishable claims. A complete fresh first-use run and new figures remain unverified.
See the [release notes](releases/v0.3.0b1.md) and [roadmap](todo.md) for scope and history.

## 1. Open the App

1. [Download the v0.3.0b1 DMG](https://github.com/SleepyLGod/research-radar/releases/download/v0.3.0b1/ResearchRadar-v0.3.0b1-macos26-arm64.dmg).
   The release also provides [SHA256SUMS](https://github.com/SleepyLGod/research-radar/releases/download/v0.3.0b1/SHA256SUMS);
   the [release notes](releases/v0.3.0b1.md) record the expected hash.
2. Open the image and copy `ResearchRadar.app` to your chosen location, such as Applications.
   Opening the image does not replace another App. Back up an existing copy before replacing it;
   do not run two copies together, as this beta uses the shared `ResearchRadar-Dev` data folder.
3. Open the copied App and look for its menu-bar icon. If macOS blocks it, verify its source and
   ask the maintainer to inspect signing. Do not disable Gatekeeper or remove quarantine to bypass it.

The App includes its Python engine; you do not need to install Python, `uv`, or Homebrew to run it.
Codex is separate: choosing it for verification requires an available executable and an existing
sign-in. The App does not bundle Codex.

### Build from source

Run from the repository root. For subsequent in-place
updates, configure a local signing certificate **before** building. Set
`RESEARCH_RADAR_SIGNING_IDENTITY` to its 40-digit SHA-1 fingerprint or use the ignored
`packaging/macos/signing.local.json` with an `identity` field. Without either, the first
build uses an ad-hoc signature that the daily updater will not replace.

```bash
./script/stage_macos_app.sh
open dist/ResearchRadar.app
```

Building requires `uv`, Python 3.12+, Swift 6.3+, and the macOS 26 SDK.
The first build downloads dependencies and creates build files. Ordinary users do not run this
each time they open the App. The script runs Swift tests, packaging, and local checks; it does not
complete every Python, offline-workflow, or manual acceptance check.
If macOS blocks a development build, check its source and ask the maintainer to inspect signing.
Do not disable system security protections.

**Daily updates (current source, not the beta tag):** open `dist/ResearchRadar.app`
directly for normal use. After edits, let any jobs finish, quit the App and run
from the repository root:

```bash
./script/update_app.py && open dist/ResearchRadar.app
```

The updater requires the same certificate, not ad-hoc signing. The first run builds and
records fingerprints. Later docs/test-only changes skip the build; UI-only changes reuse the
bundled engine. Python or dependency changes rebuild it. If dependencies are out of sync, run
`uv sync --locked --extra dev --extra app-build`. Keep `.build/` and `.venv/`.
The updater verifies signatures and runs an isolated engine preflight before swapping bundles.
The old App goes to Trash inside the staging folder. Updating does not launch, publish or commit.
Keep personal data in App support or ignored `research-radar-data/`; review staged changes
and never force-add private files.

Look for the icon in the menu bar at the top of your screen:

- Left-click to open or close the panel below the icon.
- Right-click for the native menu, including running the selected topic, pausing schedules, and quitting.
- Use the upper-right control to switch between compact and expanded views.
  In current source, the toolbar topic menu applies to **Overview**, **Papers** and **Reports**.
  Diagnostics are under **Settings > Storage & Diagnostics**, also reachable from errors.
- Click outside the panel or press Escape to close it without cancelling research.
  If a confirmation dialog is open, deal with that first.

**Current source (unreleased):** the compact panel opens from the menu bar. Expand it to
a movable, resizable workspace that stays open when you switch to another app. Switching
modes keeps you on the same display. Closing the workspace does not quit the App.
On the overview, expand current setup notices and previous research outcomes separately.

The App has its own settings. It does not automatically read the CLI's `config.yaml`.
Even if you already use the CLI, check the topic, providers, recipient, and schedule saved in the App.

## 2. Set Up Your First Topic

**Unreleased source only:** setup now starts with language, models and the accounts
needed for those choices. Appearance follows the system unless changed in Settings.
English reports skip the Chinese writer. Next, describe a topic and generate a draft
(uses your configured provider), or enter it manually. Review both sets of queries and
save. The last screen offers **Finish without running** or **Start first research**.
The toolbar topic menu's **New topic** uses the same editor; saving a second topic does not start research.

Built-in models have [planning presets](reader-input-evidence.md). Custom Reader,
Verifier and Chinese writer limits and explicit overrides can be declared under
**Settings > Models & Services > Full-paper reading limits**, separately for each exact model. Use documented
context capacity and output/thinking/overhead reserves; unknown or insufficient capacity
stops rather than shortening papers. A connection check does not establish these limits.
The source App passes declarations through to the same CLI research configuration; it does
not guess capacities or migrate old settings automatically; changes require an explicit save.
Chinese topics also check the writer's exact model before admission. English topics do not
require a capacity declaration for an unused Chinese writer; local routes remain exempt.
This is not included in the downloadable
v0.3.0b1 package. [Publication integration and limitations](chinese-publication.md).

The published v0.3.0b1 setup below has four steps, and you can go back to change your choices.
Closing the panel does not quit the App. Saved settings survive a restart; unsaved API keys are
not stored as form drafts.

### Step 1: Appearance and language

Choose System, Light, or Dark, and choose the interface language:
Follow System, Simplified Chinese, or English. You can change these later in **Settings > General**.

**Interface language and report language are separate.** Switching the interface to English does
not change an existing Chinese topic. A new topic starts with the report language matching the
current interface; you can choose Chinese or English independently before saving it.

### Step 2: Research services

| Service | What it does | What you need |
|---|---|---|
| DeepSeek | Drafts topics, summarizes sources, reads papers, and translates reports | A DeepSeek API key |
| Tavily | Searches the web to supplement paper discovery | A Tavily API key |
| Codex, the default verifier | Checks proposed public claims against their evidence | An executable, existing sign-in, and access to the selected model |

An API key is a credential issued for software to use. **It is not your account password.**
Each service uses its own account and allowance. Topic generation, connection checks, and research
may use credits or incur charges; check the relevant account. Keep keys out of chats, screenshots,
and Git.

1. Open the official key link in the DeepSeek section, obtain a key, paste it, and click
   **Save DeepSeek key**.
2. Do the same for Tavily with **Save Tavily key**. The default App setup needs both services.
3. Check that each says **Saved in Keychain**. An empty input after saving is normal;
   you do not need to enter the key for every report.
4. If Codex is detected, click **Use detected Codex installation**.
   An already valid saved path does not need to be selected again.
5. Otherwise, use **Advanced: executable file** to select the Codex executable.
   This means a program file, not a paper, project folder, or API key.
   The App does not install or sign in to Codex for you.

An npm-installed Codex also needs Node.js. The provider recognizes the standard npm launcher
and looks for Node on PATH, beside the launcher, in its npm installation prefix, or in common
Homebrew/local bin directories. It does not load your shell configuration, install Node, or
widen the engine's PATH. If Node cannot be found, the check reports that requirement.
Native Codex executables keep their existing launch behavior.

The default reader is DeepSeek `deepseek-flash`, with thinking explicitly enabled and
`reasoning_effort: high`. The default verifier is Codex `gpt-6-luna` with `xhigh` effort.
On startup, the updated App migrates its former `gpt-5.6-luna` verifier route while preserving
the chosen effort. Custom models and a selected DeepSeek verifier are left unchanged. This
source change does not update an already installed App or the existing beta download.
The source App offers the effort levels listed for the chosen model. These settings do not change your global Codex configuration
or guarantee that your account can use a particular model.

If Codex is unavailable, you can explicitly choose DeepSeek verification and confirm the warning.
The App does not switch automatically. That choice uses DeepSeek for both reading and verification,
rather than checking across two services.
Custom providers and advanced model routing remain available through the [CLI configuration](providers.md),
not through this version of the App.

Keep these states separate:

- **Saved:** the credential exists locally; the requesting program may still need permission to read it.
- **Program found / configuration complete:** local requirements are met; connectivity is not proven.
- **Connection check passed:** the listed checks succeeded at that time.
  This does not guarantee research quality, future connectivity, or delivery.

### Step 3: Create and review a topic

Describe what you want to follow. For example:

> Follow long-term memory for LLM agents, especially updates, forgetting, conflict handling, and
> evaluation. Exclude traditional hardware storage.

Choose the report language, then click **Generate topic draft**.
**This calls a model**; it is not an entirely local form action.
It uses the configured `topic_bootstrap` route, accepts Chinese or English descriptions, and
reports model failures rather than silently substituting a heuristic profile.
Review the name, research focus, and search scope. Expand the advanced section to edit queries,
concept groups, and exclusions. Read any quality warnings before saving.

The default full-text read limit is 2 papers. The final setup page shows the count;
this version has no UI control to edit it, and two useful reads are not guaranteed.
Later, use **Topics** in the published beta or the toolbar topic menu in current source.
Changing the interface language does not rewrite saved topics.

### Step 4: Check and start

1. Review the topic, report language, full-text read count, and actual model routes.
2. Click **Test connections**. This sends model requests and one small search, which may use credits.
   It does not check WeChat or SMTP.
3. Resolve failures for the service shown. After changing a key, model, or effort, run the checks again.
4. Leave delivery and daily scheduling disabled for now, then click **Start first research**.

You can also choose **Finish without running** and use **Run Now** later.
Research needs network access. Time varies with discovery, full-text retrieval, models, and paper count.
Some settings are locked while work is active or queued; wait or cancel the task before changing them.

## 3. Read the Report

The overview separates the latest attempt from the last useful report.
Open **Reports**, select a report, and open its body.
Source, full-text read, and verified-claim counts belong to that report, not to a newer failed attempt.

| Result | What it means |
|---|---|
| A complete daily report with public deep-reading content | Ready to read and eligible for delivery |
| Partial Chinese daily (current source) | Open the reviewed papers locally. The report explains omissions; it cannot be delivered and does not advance source history. |
| No eligible new candidates | This run found no eligible new papers to read; it does not mean Codex rejected every claim |
| Incomplete research or insufficient evidence | Open Diagnostics to distinguish search, retrieval, reading, and verification problems |

The read limit is not an output promise. Insufficient evidence does not lower the publication threshold,
and empty results are not automatically delivered.
If the optional PDF figure helper fails, its figures are omitted and the reason is recorded in
diagnostics. This does not discard an otherwise valid report or relax its evidence requirements.
If there is already a useful daily report today, **Run Now** selects it.
Use **Run Again** and confirm to start a new attempt. This is not a resume operation and may incur new charges.

Research continues when the panel closes. Use the task's cancel action to stop it.
Use the menu-bar right-click menu to quit. Quitting cancels current work and stops App scheduling;
it does not leave a hidden scheduler running.

### Read a Paper by Link or Local PDF (Unreleased Source)

Choose **Read Paper** in the compact panel or workspace navigation. Paste an arXiv abstract/PDF link, an OpenReview
forum/PDF link with just its `?id=...`, or a public HTTP(S) direct link ending in `.pdf`.
Do not include login details or extra parameters. A PDF download may follow a public
redirect with a temporary query; the saved source does not include that redirect.

Alternatively, choose **Choose PDF** and select a readable PDF (up to 64 MiB).
Selection alone does not start a model. Starting a local reading saves a private workspace
copy under `imports/` so a background job does not depend on the original path. The
configured models receive paper content, not the selected filename or path. Only submit
content you may share with those providers. Local import skips network acquisition;
it does not make model inference offline or change proxy settings.

Within a topic, identical PDF bytes identify the same import even after renaming.
Changed bytes are a separate import, not an inferred publication version. Local imports
do not merge with URL readings by title. The ledger and evidence use a SHA-256 content
reference instead of a clickable file URL.

Select a topic and choose **Start Reading**. The app checks local readings first and
starts new papers immediately. For an exact version, **Open Reading** is the default;
only **Read Again** reruns it. A link without a version (including OpenReview) can show
a related reading but never assumes an exact match. A source alone is not a reading.

Reading uses the topic's language and configured models, not discovery or search. Model
charges may apply. A web page or abstract cannot substitute for readable PDF full text.
Stay in the progress view to open the result automatically, or choose **Keep in Background**
and leave the app running. Reopen **Read Paper** to stop the job. Background
completion offers an in-app shortcut without switching views. Readings appear in Papers;
partial readings identify gaps. They stay local, do not count as daily runs and cannot be
sent by email, sent to WeChat, published to the public archive or exported for Zhihu.

### Check a citation (unreleased source)

From **Overview**, choose a paper title in the latest issue. Select a numbered citation
beside a paragraph to see its original passages. The evidence opens alongside the text
when space permits, or in a sheet in a narrow window. Close it to continue reading.
Older reports without paragraph links still have the **Evidence** view.
See the [reader in action](../README.md#inside-the-reader).

### Unreleased Candidate: Papers Across Reports

Native views and paper readings use bundled
[Sleet Mono](https://github.com/Case3y/sleet-mono) for English and numbers. Chinese text,
system menus and standard window controls retain system fonts. Full HTML reports keep
their original formatting.
The bundle includes the upstream MIT notice; no system font installation is required.

The current source candidate adds **Papers** to the full workspace. It is not in the published
`v0.3.0b1` download. Select a topic, search its saved papers, or filter for **With reading** and
**Source only**. Open a paper to see its inclusion dates and recorded versions. Each occurrence
links back to its original report; a public reading also offers its text and evidence.

Dates mean inclusion in a saved report, not publication or the first search result. A reading of
v1 does not mark a source-only v2 as read. Missing version information remains unknown. Identity
uses identifiers in saved source URLs; similar titles alone are not merged. Unavailable reports
are flagged rather than treated as empty history.

The ledger reads existing report metadata on demand without models, searches, credentials, or
delivery. It can be rebuilt after restart; it does not rewrite reports or keep a second copy of
their prose. Reading the ledger does not generate classifications or relationships.
Offline projection/protocol/navigation checks do not replace physical-input acceptance.

### Unreleased Candidate: Organize Saved Papers

In **Papers**, choose **Organize** (or **Reorganize**) and review the confirmation. This uses
the configured reader model and may incur charges. It organizes the topic's saved public deep
reads, not new search results or PDFs; it does not start research or delivery. Each operation
uses all saved reports for the selected topic; there is no report/date-range picker yet.
Automatic/incremental organization is not implemented. Serialized input above 512,000 characters
is rejected before the model call rather than silently truncated; the previous snapshot remains.
Long-running topics may reach this limit, and larger-topic use has not been accepted.

**Classification** groups papers by the saved AI-proposed facets and supports text/keyword
filters. One paper can appear in several groups. **Relations** shows saved, typed paper-to-paper
connections; selecting an edge reveals its reason and evidence from both papers. **View evidence
in report** opens the original reading at the cited claim. Report fingerprints prevent silently
opening changed source content. Returning keeps the selected relation and current graph view.
Saved views need no model or credential access. A failed or stopped operation retains the previous
snapshot; a snapshot already committed before stopping is not rolled back.

These are research aids, not independent verification or scientific consensus. A two-paper real
comparison improved some categories and citations, but still exposed weak relationship labels,
lost qualifications and incomplete citation coverage. Review the evidence before relying on a
connection. User-edited facets, structure diagrams, periodic consolidation and larger-topic quality
remain future work; physical keyboard, VoiceOver and multiple-display checks remain incomplete.
These changes are source candidates, not an update to the existing beta download.

## 4. Optional: WeChat Drafts and Private Email

In the source App, open **Settings > Delivery**. Use **Configure** to save credentials
without turning on automatic delivery. Channel changes require an explicit save.
**Once enabled and saved, future manual research runs automatically queue delivery of eligible reports.
There is no additional confirmation for each automatic delivery.**
WeChat and email run as separate jobs. A scheduled run requests only the channels
selected for its topic and enabled globally when the job is queued.

To read before sending, leave both switches off during research. Once a report exists, configure
and enable the channel you want, then use the report's delivery button and confirm.
Saving delivery settings alone does not send old reports.
Turning a channel off and saving pauses it for all future runs but keeps topic selections.
Re-enabling it resumes those selections for future runs only. To remove a selection,
uncheck the channel in the topic's schedule and save the schedule.

### Create a WeChat draft

1. In **Settings > Delivery > WeChat draft**, enter your Official Account's `AppID`, `AppSecret`, and author,
   then click **Save WeChat settings**. You can save credentials without enabling automatic delivery.
2. Click **Choose cover…** to preview a PNG or JPEG, limited to 2 MiB and 40 megapixels.
   **Choosing does not upload it.** **Upload cover** requires confirmation and uploads it to the
   account's permanent material library. You can also enter an existing cover media ID.
3. Check the enabled channel and saved cover, then use **Create draft** in the report's WeChat section
   and confirm.
4. Review text and images in the official WeChat draft box before deciding whether to publish.

ResearchRadar **creates drafts only. It does not publish or mass-send.**
Uploading a cover does not create a draft.
The account needs the relevant API permissions. If WeChat reports an IP allowlist error,
check the outbound public IP in the response rather than assuming the account identity is wrong.
If upload succeeded but saving settings failed, use **Save uploaded cover** to retry local saving only.
For an unknown result, inspect the material library or draft box before retrying;
another request may create a duplicate.

### Send private email

In **Settings > Delivery > Private email**, enter the SMTP host, port, username, app password,
sender, and one recipient. Click **Save email settings**.
**New configurations default to implicit TLS; the App preserves the saved mode and has no STARTTLS selector.**
The CLI supports more SMTP options. Do not copy a STARTTLS/587 example into this App form.

For a first Gmail test, send to yourself:

| Field | Value |
|---|---|
| SMTP host | `smtp.gmail.com` |
| Port | `465` |
| Username and sender | Your full Gmail address |
| App password | A 16-character Gmail App Password, not your regular account password |
| Recipient | Your own address for the first check |

Gmail App Passwords require Google's two-step verification setup.
If your account does not offer that option, check the provider's supported SMTP authorization
instead of repeatedly entering your regular password.
For another provider, use its implicit-TLS SMTP settings.

Click **Send email** on the report, review the sender and recipient, and confirm.
This sends the existing report without running research again.
The message includes HTML and plain text. Safe PNG/JPEG figures are embedded with CID attachments;
they do not depend on an online Archive.
This is one-to-one private delivery, not a subscription, bulk-mail, or marketing service.

Each channel keeps its own status. A failed email does not undo a report or a successful WeChat draft.
Sending again after success or an unknown outcome requires extra confirmation.
**Unknown does not mean failed.** Check the inbox or draft box first.
The App does not automatically resend an unknown delivery.

## 5. Optional: Daily Scheduling

In the unreleased source, a new schedule starts off with no channels selected. Existing
selections are preserved, including when you only edit the time. The published v0.3.0b1
uses the older Settings layout and captures globally enabled channels on schedule save.

1. Select the topic in the toolbar menu, choose **Edit current topic**, then **Daily schedule**.
2. Choose a time, select **Enable for selected topic**, check delivery choices, and click **Save schedule**.
3. Check that neither **Settings > General > Pause all schedules** nor the topic's pause switch is enabled.
   Saving a schedule does not clear a global pause.
4. If you want the App to start when you sign in to your Mac, explicitly enable **Start at Login**
   and confirm approval in System Settings. The App switch records your preference; it does not prove
   that macOS has approved the login item.

Daily times use the Mac's current calendar and time zone. The App must remain running;
closing its panel is fine. **Quitting stops scheduling.**
App scheduling does not install a persistent helper or launchd job.
Report dates use Gregorian `YYYY-MM-DD` in the user's time zone, independently of the system's
display calendar. The non-Gregorian report-date issue has been fixed and covered by offline tests.
The CLI's launchd scheduler is separate. Resolve detected legacy conflicts first;
the App does not delete those jobs for you.

After sleep or a period when the App was not running, only today's unattempted task is considered.
Earlier days are skipped. If yesterday was missed and you open the App at 08:00 for a 09:00 schedule,
it waits for 09:00 today.
Failed or cancelled attempts do not loop automatically; fix the problem and retry manually.
If scheduling stopped after an error, use **Recheck and resume** in Settings.
Failed recovery validation keeps it stopped rather than bypassing damaged state.

## 6. Why Keychain May Ask Again

Entering an API key saves a credential. macOS **Allow / Always Allow** authorizes a particular
program to read a particular Keychain item.
The password requested is usually your local Keychain password, not the DeepSeek API key.

Different items or requesting programs may need separate approvals.
Several prompts during one run do not necessarily mean the same key is being saved repeatedly.
They also do not prove everything is normal: record the requesting program and item name if something
looks wrong, but never record the password.

You do not need to re-enter a saved API key for every report.
A cleared input and a saved indicator do not mean access has been authorized.
Use **Always Allow** only after confirming both the requester and the item belong to trusted ResearchRadar
components. Do not allow all applications, save keys in plaintext, or change Keychain ACLs to silence prompts.

**Local self-signing has not solved authorization across updates.**
A rebuilt development App may ask again even after Always Allow.
Do not expect every future build to retain permission.
See the [Keychain authorization notes](usage.md#macos-app-keychain-authorization).

## 7. Troubleshooting

In **Settings > Storage & Diagnostics** (**Diagnostics** in the published beta), click
**Copy redacted diagnostics** and describe your action,
the visible error, and whether delivery actually arrived.
Copying uses existing state; it does not run checks, read key values, or resend.
Inspect screenshots before sharing them for email addresses, keys, private paths, or unpublished reports.

- **Missing configuration:** check saved credentials, the Codex executable, and the selected verifier.
  Finding a program does not prove it is signed in.
- **Selecting Codex:** choose the executable file itself, not a command with arguments.
  Paths containing spaces or Chinese characters are supported; do not add quotation marks yourself.
  CLI configuration still supports [commands with arguments](providers.md#cli-agent-providers).
- **Connection check failed:** check the named service's credentials, access, quota, and network.
  You do not need to re-enter every provider's key.
- **Codex requires a newer version:** update the Codex installation at the selected path, then
  explicitly run the connection check again. A valid executable path alone does not establish
  model compatibility. Failure details retain redacted startup and trailing output within 500
  characters; they are not a complete transcript, and old truncated output cannot be recovered.
- **Research stopped:** use the latest attempt's time, stage, and reason, not statistics from an older report.
- **Zero reads or accepted claims:** distinguish no candidates, insufficient full text, reader failure,
  and actual verifier rejection before blaming Codex.
- **Unknown delivery:** inspect the inbox or WeChat account before clicking retry.
- **Disabled settings:** active or pending jobs block changes that affect behavior.
  Wait for completion or cancel the task.
- **Damaged saved state:** retain files and diagnostics and ask the maintainer for help.
  Do not delete the whole data directory to reset it.

Report completion and failure notifications are off by default.
Enable them in **Settings > General** to request macOS permission.
They cover newly completed useful reports and failed research, not empty results,
cancellations, or channel-only delivery. Clicking opens the report or Diagnostics.
A notification failure does not change the research result.

## 8. Local Data and Current Limits

The published v0.3.0b1 App stores data under `~/Library/Application Support/ResearchRadar-Dev/`:

- `config/app-config.json`: App settings, topics, and delivery configuration, without secret values.
- `state/`: queue, report index, schedules, and interface state.
- `workspace/runs/`: reports, images, and research artifacts.
- `workspace/cache/model_calls/`: rebuildable model cache.
- `jobs/`: job records and diagnostics.

This directory is not disposable cache. Do not reuse it as a CLI `--root`.
You can explicitly import source-history JSONL from an old CLI data folder in Settings;
reports, settings, cache, and secrets are not imported automatically.

Use **Settings > Storage** to inspect usage, set an optional model-cache limit, or confirm cache cleanup.
The limit is off by default. Automatic size checks currently run after new cache writes.
After lowering the limit, an all-cache-hit workload may remain above it.
Manual cleanup affects only the App's model cache, not reports or source history.
Reports and ordinary artifacts are local plaintext files. Protect them with system disk encryption
and account permissions; the App is not an encrypted document vault.

Archive/RSS and Zhihu export remain available through the [CLI guide](usage.md).
There are no App pages for those channels. A true multi-run weekly report is outside this version.
The published DMG is a locally signed Pre-release, not a stable or notarized installer.
Publishing the download does not complete the outstanding acceptance checks above.

To uninstall, quit first and move the chosen `.app` to Trash.
Reports, App data, and Keychain items remain by default.
Back them up and confirm each item before any separate cleanup; do not bulk-delete unfamiliar paths.
