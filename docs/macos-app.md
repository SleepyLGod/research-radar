# macOS App Guide

[简体中文](macos-app.zh-CN.md) · [Project README](../README.md)

ResearchRadar lives in your Mac's menu bar. It finds papers, reads full texts, checks evidence,
and lets you read the report without using the terminal.
For your first run, **make one local report. Set up delivery and scheduling later.**

**[v1.0.6](https://github.com/SleepyLGod/research-radar/releases/tag/v1.0.6)**
is for **macOS 26 on Apple Silicon (arm64)**. **Locally signed, not
Apple-notarized. The local Gatekeeper assessment rejected the App.** macOS
may block it. See the [release notes](releases/v1.0.6.md) for verification limits.

## 1. Open the App

1. [Download the v1.0.6 DMG](https://github.com/SleepyLGod/research-radar/releases/download/v1.0.6/ResearchRadar-v1.0.6-macos26-arm64.dmg).
   The release also provides [SHA256SUMS](https://github.com/SleepyLGod/research-radar/releases/download/v1.0.6/SHA256SUMS);
   the [release notes](releases/v1.0.6.md) record the expected hash.
2. Open the image and copy `ResearchRadar.app` to your chosen location, such as Applications.
   Opening the image does not replace another App. Quit older copies and back up the App and workspace before upgrading;
   do not run two copies together, as these versions share the `ResearchRadar-Dev` data folder.
   For rollback, restore the pre-upgrade backup. If a partial email was interrupted, check the recipient's inbox before resending.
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

**Daily updates (source builds):** open `dist/ResearchRadar.app`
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
  The toolbar topic menu applies to **Overview**, **Papers** and report history.
  Diagnostics are under **Settings > Storage & Diagnostics**, also reachable from errors.
- Click outside the panel or press Escape to close it without cancelling research.
  If a confirmation dialog is open, deal with that first.

The compact panel opens from the menu bar. Expand it to
a movable, resizable workspace that stays open when you switch to another app. Switching
modes keeps you on the same display. Closing the workspace does not quit the App.
On the overview, expand current setup notices and previous research outcomes separately.

The App has its own settings. It does not automatically read the CLI's `config.yaml`.
Even if you already use the CLI, check the topic, providers, recipient, and schedule saved in the App.

## 2. Set Up Your First Topic

Setup now starts with language, models and the accounts
needed for those choices. Appearance follows the system unless changed in Settings.
English reports skip the Chinese writer. Next, describe a topic and generate a draft
(uses your configured provider), or enter it manually. Review both sets of queries and
save. The last screen offers **Finish without running** or **Start first research**.
The toolbar topic menu's **New topic** uses the same editor; saving a second topic does not start research.

In the current source, **Settings > Models & Services > Input estimates and batching (optional)**
lets you override [planning presets](reader-input-evidence.md) per model. You can run or
schedule research without these values. Estimates help group review requests; they never
shorten papers or block research. Provider limits and response validation still apply.
This change does not update previously downloaded packages.

The step numbers below follow the older v0.3.0b1 setup. In v1.0.2, use the setup
flow above. The model defaults and migration notes below apply to v1.0.2.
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

**v1.0.2 defaults and migration.** The default reader is DeepSeek `deepseek-flash`, with thinking explicitly enabled and
`reasoning_effort: high`. The default verifier is Codex `gpt-6-luna` with `xhigh` effort.
On startup, the updated App migrates its former `gpt-5.6-luna` verifier route while preserving
the chosen effort. Custom models and a selected DeepSeek verifier are left unchanged.
The App offers the effort levels listed for the chosen model. These settings do not change your global Codex configuration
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
Later, use the toolbar topic menu (**Topics** in v0.3.0b1).
Changing the interface language does not rewrite saved topics.

### Step 4: Check and start

1. Review the topic, report language, full-text read count, and actual model routes.
2. Click **Test connections**. This sends model requests and one small search, which may use credits.
   It does not check WeChat or SMTP.
3. Resolve failures for the service shown. After changing a key, model, or effort, run the checks again.
4. Leave delivery and daily scheduling disabled for now, then click **Start first research**.

You can also choose **Finish without running** and use **Research Now** later (**Run Now** in v0.6).
Research needs network access. Time varies with discovery, full-text retrieval, models, and paper count.
Some settings are locked while work is active or queued; wait or cancel the task before changing them.

## 3. Read the Report

Overview shows the latest daily run separately from the most recent daily report with a deep reading.
Individual paper readings do not replace that daily report.
Open **Overview > Report history** (**Reports** in v0.6), then select a report.
Source, full-text read, and verified-claim counts belong to that report, not to a newer failed attempt.

| Result | What it means |
|---|---|
| A complete daily report with public deep-reading content | Ready to read and eligible for delivery |
| Partial Chinese daily | Read the reviewed papers and see what was omitted. Local only in v0.8.0. In [v0.9.0](releases/v0.9.0.md), eligible briefs can be emailed after explicit confirmation. No automatic delivery, WeChat draft or source history update. |
| No eligible new candidates | This run found no eligible new papers to read; it does not mean Codex rejected every claim |
| Incomplete research or insufficient evidence | Open Diagnostics to distinguish search, retrieval, reading, and verification problems |

The read limit is not an output promise. Insufficient evidence does not lower the publication threshold,
and empty results are not automatically delivered.
If the optional PDF figure helper fails, its figures are omitted and the reason is recorded in
diagnostics. This does not discard an otherwise valid report or relax its evidence requirements.
If there is already a useful daily report today, **Research Now** selects it.
Use **Run Again** and confirm to start a new attempt. This is not a resume operation and may incur new charges.

Research continues when the panel closes. Use the task's cancel action to stop it.
Use the menu-bar right-click menu to quit. Quitting cancels current work and stops App scheduling;
it does not leave a hidden scheduler running.

### Read a Paper by Link or Local PDF

Choose **Read Paper** in the compact panel or workspace navigation. Paste an arXiv abstract/PDF link, an OpenReview
forum/PDF link with just its `?id=...`, or a public HTTP(S) direct link ending in `.pdf`.
Do not include login details or extra parameters. A PDF download may follow a public
redirect with a temporary query; the saved source does not include that redirect.

Daily and individual downloads use the configured HTTP proxy and bypass rules, including on
redirects. Direct connections require a public IP. With a proxy, ResearchRadar sends the hostname,
not a synthetic DNS address, and relies on the proxy for final resolution. It cannot verify the
proxy's final IP independently. If the proxy fails, the app does not retry directly.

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

### Check a citation

From **Overview**, choose a paper title in the latest issue. Select a numbered citation
beside a paragraph to see its original passages. The evidence opens alongside the text
when space permits, or in a sheet in a narrow window. Close it to continue reading.
Older reports without paragraph links still have the **Evidence** view.
See the [reader in action](../README.md#inside-the-reader).

**Unreleased:** Following a reference from the synthesis or graph focuses the
cited claim. If no paragraph links to it, the reader opens it in the evidence
list. **Evidence** still shows the full list. A repeated table appears once per
section; the other paragraphs keep their citations.

Open a saved figure to zoom, drag or fit it to the window. Press Esc to return.
Daily and individual readings can include paper figures. When the original PDF
and preview match the saved location record, the reader renders a sharper image
locally. Otherwise it keeps the preview, including in older reports.

### Papers Across Reports

Native views and paper readings use bundled
[Sleet Mono](https://github.com/Case3y/sleet-mono) for English and numbers. Chinese text,
system menus and standard window controls retain system fonts. Full HTML reports keep
their original formatting.
The bundle includes the upstream MIT notice; no system font installation is required.

Open **Papers** in the full workspace. Select a topic, search its saved papers, or filter for **With reading** and
**Source only**. In **Library**, select a paper to open its most recent saved reading. The clock
opens its inclusion dates and versions. Source-only papers open that history directly, as in
the v0.6 ledger. Each occurrence links back to its original report.

**Unreleased:** Each reading keeps its own row. Repeated source-only listings
with the same URL and version share a date range. Use the report menu on that
row to open any of the original reports.

Dates mean inclusion in a saved report, not publication or the first search result. A reading of
v1 does not mark a source-only v2 as read. Missing version information remains unknown.
Unavailable reports are flagged rather than treated as empty history.

**v1.0.6:** Library shows one row for confirmed copies or editions of a work.
It uses paper identifiers, identical PDF content or an explicit author statement
that links the paper to its preprint. A matching title or an ordinary citation is
not enough. Searching an older title still finds the work. The row opens the latest
saved reading, not necessarily the latest publication. Use the clock to open a
different version. Grouping does not change daily selection or retries.

**Daily selection (v1.0.2):** Two papers with the same title but
different arXiv IDs or different DOIs can both be selected. A shared title can
still connect a preprint to its published version in a daily report. If that
title was the only link and later changes, the other paper does not inherit
the first paper's reading history. A listing alone is not a successful read.
Failed downloads can be retried and new arXiv revisions remain eligible.
Existing reports are not rewritten.

**Since v1.0.3:** Daily research checks saved reports, including partial ones.
A paper listed earlier can still get its first full read without being advertised as
a new source. Among eligible numbered arXiv versions, the newest takes precedence.
If a download exactly matches a previously read PDF or one already read in this run,
it takes no reading slot and does not appear as a new source. Without a matching PDF,
the normal eligibility checks apply.

**v1.0.5:** A paper can describe how to list results in its abstract without
being classified as a resource list. List wording is checked in paper titles;
survey wording still counts in abstracts. Relevance and ranking still determine
which eligible papers get a reading. **Seen Before** means a source appeared
earlier, not that it was read. Check **Library** for saved readings.

If reading slots remain, a web link can qualify when it leads directly to a
complete PDF. Checking the link is not a reading attempt. The Library count
follows the active search and filters. In a partial daily report, the reader
shows gaps for the selected paper when available, not another paper's gaps.

The ledger reads existing report metadata on demand without models, searches, credentials, or
delivery. It can be rebuilt after restart; it does not rewrite reports or keep a second copy of
their prose. Reading the ledger does not generate classifications or relationships.
Offline projection/protocol/navigation checks do not replace physical-input acceptance.

### Organize Saved Papers

Open **Papers** and choose the scope:

- **Topic synthesis** uses all eligible saved readings and the configured Reader.
  Create or update it explicitly. When up to date, the regenerate action is in the **…** menu.
- **Focused study** asks one question about one or more paper versions. Select the
  readings and a model for this run. You do not need a topic synthesis first. Even
  selecting every paper saves a separate study, not a new topic synthesis.

Reopen a study from the scope menu by question and local time. Synthesis and Explore
follow the selection. The ledger always shows the entire topic. New readings do not
rewrite saved answers. Updating the topic synthesis does not rerun studies.

Both actions can incur charges. Eligible facts may come from local PDFs
or partial reports.

**v1.0.5:** New requests send the question, paper details, source URLs,
known gaps and all facts with matching verification records. Original excerpts
remain available locally instead of being sent separately. Older readings
without matching records stay readable but do not supply facts to new studies
or syntheses. Neither action searches, rereads, delivers or trims input to fit.

If Codex CLI rejects the request for exceeding its character
limit, a larger model context window will not help. To work with fewer papers,
start a **Focused study**. It leaves your topic synthesis intact.

**Synthesis** opens with the saved research question, judgments and open questions when available.
Expand the analysis or evidence separately. Evidence is
grouped by paper; expand a fact's excerpts to check the wording. Returning from
the source report restores your reading position. These interpretations have not been
independently verified; a citation is a way to check the reasoning, not proof of it.

**v1.0.6:** When refreshing the whole topic, the app can omit a judgment
with an empty citation list and keep the other cited judgments and graph.
If every proposed judgment lacks citations or a citation points to an unknown
fact, the update fails and the previous snapshot stays available. Focused
studies still require citations for every judgment.

In the unreleased build, expanding evidence for a judgment that cites several
papers shows each title and its fact count. Click a row to read its facts or
right-click to copy the original title. A single paper's facts appear directly.
Synthesis and Explore use available versions or source domains to distinguish
matching names. While a citation loads, you can go back without passing through
the daily report or its delivery controls.

When a snapshot includes multiple editions of a work, Synthesis shows both
work and version counts. Explore draws one node for the work. Open **Version
comparison** in its details to see any saved relations between editions.
Each citation opens the version it came from, even when another version is
shown by default. Viewing an old snapshot does not regenerate it.

**Explore (v0.6)** combines the separate Classification and Relations views
in v0.5.0. Expand the classification tray to show group numbers. Choose a dimension and select a group to
highlight its members and their saved connections. A paper can have several group numbers;
sharing a group does not create a relation. Select a paper for its grouping rationale or a line
for the reason and sources on both sides. Solid lines represent source statements and dashed
lines represent AI interpretations. Filter by text, keywords or relation type.

If two papers have several relations, select one in the detail pane and expand either paper's
excerpts. Switching relations changes the evidence without adding a step to Back. Drag the
divider to resize the group list or, in narrow windows, the detail pane. **View evidence
in report** opens the original reading at the cited claim. Report fingerprints prevent silently
opening changed source content. Returning keeps the selected relation and current graph view.
Saved views need no model or credential access. A failed or stopped operation retains the previous
snapshot; a snapshot already committed before stopping is not rolled back.

These are research aids, not independent verification or scientific consensus. A two-paper real
comparison improved some categories and citations, but still exposed weak relationship labels,
lost qualifications and incomplete citation coverage. Review the evidence before relying on a
connection. User-edited facets, structure diagrams, periodic consolidation and larger-topic quality
remain future work; physical keyboard, VoiceOver and multiple-display checks remain incomplete.

## 4. Optional: WeChat Drafts and Private Email

Open **Settings > Delivery**. Use **Configure** to save credentials
without turning on automatic delivery. Channel changes require an explicit save.
**Since v0.7.0:** manual research and retries save the report without automatic delivery.
To send an eligible report, use its WeChat draft or email action and confirm. Scheduled runs
still request the channels selected for the topic and enabled globally at queue time. They run
as separate jobs without another prompt. A manual attempt counts for that topic and day:
the scheduler will not repeat it or deliver it later.

**v0.6.0:** manual research also queues all enabled channels automatically. For local-only
reports on that release, disable both channels before running.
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

Since v0.7.0, a new schedule starts off with no channels selected. Existing
selections are preserved, including when you only edit the time. The previous v0.3.0b1
uses the older Settings layout and captures globally enabled channels on schedule save.

1. Select the topic in the toolbar menu, choose **Edit current topic**, then **Daily schedule**.
2. Select **Enable for selected topic**, choose a time, check delivery choices, and click **Save schedule**.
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

In **Settings > Storage & Diagnostics** (**Diagnostics** in v0.3.0b1), click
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

The v1.0.2 App stores data under `~/Library/Application Support/ResearchRadar-Dev/`:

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
The published DMG contains a locally signed App without Apple notarization.
Publishing the download does not complete the outstanding acceptance checks above.

To uninstall, quit first and move the chosen `.app` to Trash.
Reports, App data, and Keychain items remain by default.
Back them up and confirm each item before any separate cleanup; do not bulk-delete unfamiliar paths.
