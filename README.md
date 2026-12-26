# ResearchRadar

**Ask several papers one question. Follow the answer back to the evidence.**

Read a PDF, follow a topic in a daily brief, or compare papers you’ve already read.
ResearchRadar runs on macOS, with a CLI for scripted research.

[简体中文](README.zh-CN.md) · [See the reader](#inside-the-reader) · [Browse published reports](https://sleepylgod.github.io/research-radar/archive/) · [RSS](https://sleepylgod.github.io/research-radar/archive/feed.xml)

<p align="center">
  <img src="docs/assets/research-radar-cover.jpg" width="100%" alt="A radar finds papers, a passage points to a table row, and related papers branch out from the page.">
</p>

**[Download v1.0.2](https://github.com/SleepyLGod/research-radar/releases/tag/v1.0.2)** · Apple Silicon, macOS 26 · [Release and upgrade notes](docs/releases/v1.0.2.md)

**Locally signed, not notarized by Apple.** The local Gatekeeper assessment
rejected the App. macOS may prevent it from opening. [Verification limits](docs/releases/v1.0.2.md#verification-limits).
Quit older copies and back up your App and workspace before upgrading.

**[v1.0.3 · build 12](docs/releases/v1.0.3.md) · Not yet released**
Daily briefs prefer the newest eligible numbered revision. A byte-for-byte
match with an already read PDF takes no extra reading slot, even at a new URL.
If an experiment lacks a necessary condition, the report can still keep
independently verified explanations of the method and its limits.

## Inside the reader

**What changed, compared with what, and at what cost?** A paper opens with its main
finding when available. Check the comparison and its limits first, then follow a
citation into the method to see how the authors ran the experiment.

**Which papers get read?**
Daily briefs skip versions with a saved deep reading in the same topic, even
from a partial brief. A paper you’ve only seen in a list, or a new revision,
can still be selected. Update the topic synthesis when you want to compare
the new evidence with earlier results.

**Why can a system retrieve more relevant memories and still get the answer wrong?**
Retrieving a record and using it correctly are different steps. In this comparison
of *MemGuide* and *MINTEval*, neither Recall@5 nor the final score tells us where
an individual answer went wrong.

In **Papers → Focused study**, choose the papers and ask your question. Read the
answer and its limits first. Expand a finding for the experimental conditions,
then open a citation to see the original passage alongside the report.

[![A saved Chinese study opens a MemGuide citation, shows the English passage on page 5 and returns to the expanded evidence.](docs/assets/focused-study.gif)](docs/assets/focused-study.png)

[Full-resolution answer](docs/assets/focused-study.png) · [Library → paper → source](docs/assets/reader.gif) · [Reader still](docs/assets/reader.png)

**Have a PDF already?** Paste an arXiv, OpenReview or public PDF link, or choose a
local file. Reopen an exact match in the same topic without another model run.
When the evidence identifies the original table cells, the reader shows the values
alongside the discussion so you can check the metric and baseline.

## From the menu bar to a research map

<p align="center">
  <a href="docs/assets/compact-en.png"><img src="docs/assets/compact-en.png" width="38%" alt="Menu bar panel with the latest Agent Memory issue and a Read Paper shortcut."></a>
  <a href="docs/assets/relations-en.png"><img src="docs/assets/relations-en.png" width="58%" alt="Explore shows four papers and two ways to compare MemGuide and MINTEval."></a>
</p>

**Check what’s new.** Open the menu bar panel to skim the latest issue, switch topics
or start a paper. In **Papers → Library**, click a paper to open its latest reading.
The clock shows earlier versions. Find past daily briefs in **Overview → Report history**.

**Why read these papers together?** In **Explore**, select a group to see which papers
share a feature, or a line to inspect a specific comparison. Here one benchmark
minimizes conflicting histories while the other introduces interference on purpose.
That difference matters before you compare scores.

*The native workspace replays saved readings, including reports with gaps. A citation
lets you inspect a model’s interpretation; it does not independently verify it.*

## Get started

| Entry point | What you need |
| --- | --- |
| [Download macOS v1.0.2](https://github.com/SleepyLGod/research-radar/releases/download/v1.0.2/ResearchRadar-v1.0.2-macos26-arm64.dmg) | Apple Silicon, macOS 26. Includes Python. Locally signed, not notarized. Read the [installation notes](docs/macos-app.md) and [checksum](docs/releases/v1.0.2.md). |
| [Build from source](docs/macos-app.md#build-from-source) | Use this checkout for the workspace shown above. |
| [CLI setup](docs/usage.md#setup) | Git, Python 3.12+ and `uv`. The CLI and App have separate settings. |

### Run a daily brief from the CLI

After [installation](docs/usage.md#setup), edit the queries in `config.yaml` and
[configure credentials](docs/usage.md#secrets). The example uses DeepSeek for reading and
Chinese writing, Tavily for web search, and a signed-in Codex CLI for verification.
Use your own topic ID if you renamed `example-topic`.

```bash
uv run research-radar run daily \
  --topic example-topic \
  --config config.yaml \
  --root research-radar-data \
  --language en --model-cache
```

On success, open `daily.md` or `wechat.html` under the printed `Created run: <RUN_DIR>`.
For one paper without discovery, see [run paper](docs/usage.md#single-paper-run).

## What stays local?

Reports live on your machine. **Local storage does not mean offline inference.**
Search services receive queries and configured models may receive paper text, including
text from imported PDFs. Requests can incur charges. [Choose providers](docs/providers.md) · [Privacy](docs/security.md)

Single-paper readings stay local.
You can explicitly confirm an email for an eligible partial brief.
The subject marks it as partial and the opening explains the gaps. These briefs
are never sent automatically or turned into WeChat drafts.

**Since v0.7, manual App runs and retries save a report without sending it.** Send
an eligible report explicitly, or select channels for a schedule. WeChat creates a
**draft**; email **sends** to the configured recipient.

The CLI can also [export an archive and RSS](docs/usage.md#public-archive-and-rss)
or [prepare Markdown for manual Zhihu import](docs/usage.md#zhihu-manual-export).

[App guide](docs/macos-app.md) · [CLI reference](docs/usage.md) · [Architecture](docs/architecture.md) · [Roadmap](docs/todo.md) · [MITNC-1.0 (MIT + NO CLAUDE)](LICENSE)
