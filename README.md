# ResearchRadar

**Ask a question across papers. Check the answer against the original passages.**

ResearchRadar is a macOS app and CLI for following a research topic or reading a single
PDF. The Mac workspace lets you compare saved readings and trace a claim to its source.

[简体中文](README.zh-CN.md) · [See the reader](#inside-the-reader) · [Browse published reports](https://sleepylgod.github.io/research-radar/archive/) · [RSS](https://sleepylgod.github.io/research-radar/archive/feed.xml)

<p align="center">
  <img src="docs/assets/research-radar-cover.jpg" width="100%" alt="A radar finds papers, a passage points to a table row, and related papers branch out from the page.">
</p>

## Inside the reader

**Why can better retrieval still give the wrong answer?** A system can find more
relevant memories and still miss the one update that changes the answer. In this
study, *MemGuide* and *MINTEval* suggest where to look. Their aggregate scores
cannot tell us which step failed on an individual question.

**[Download v0.6.0 for Mac](https://github.com/SleepyLGod/research-radar/releases/tag/v0.6.0)** · Apple Silicon, macOS 26. [Signing and upgrade notes](docs/releases/v0.6.0.md).
In **Papers → Focused study**, choose paper versions, ask a question and pick a model
for this run. Reopen the answer later without replacing your topic synthesis.

[![A saved Chinese study opens a MemGuide citation, shows the English passage on page 5 and returns to the expanded evidence.](docs/assets/focused-study.gif)](docs/assets/focused-study.png)

[Full-resolution answer](docs/assets/focused-study.png) · [Single-paper citation demo](docs/assets/reader.gif) · [Reader still](docs/assets/reader.png)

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
or start a paper. The ledger distinguishes papers you’ve read in depth from search results.

**Why read these papers together?** In **Explore**, select a group to see which papers
share a feature, or a line to inspect a specific comparison. Here one benchmark
minimizes conflicting histories while the other introduces interference on purpose.
That difference matters before you compare scores.

*The study and Explore views replay saved results in the native app. A citation lets
you check a model interpretation; it does not independently verify it.*

## Get started

| Entry point | What you need |
| --- | --- |
| [Download macOS v0.6.0](https://github.com/SleepyLGod/research-radar/releases/download/v0.6.0/ResearchRadar-v0.6.0-macos26-arm64.dmg) | Apple Silicon, macOS 26. Includes Python. Locally signed, not notarized. Read the [installation notes](docs/macos-app.md) and [checksum](docs/releases/v0.6.0.md). |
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

Single-paper readings stay local. If only some papers pass final review in a structured
Chinese daily, the App can show those papers and explain the omissions. This partial issue
is not eligible for delivery.

Delivery is off by default. For eligible dailies, WeChat creates a **draft**; private email
**sends** to the configured recipient. The CLI can also [export an archive and RSS](docs/usage.md#public-archive-and-rss)
or [prepare Markdown for manual Zhihu import](docs/usage.md#zhihu-manual-export).

[App guide](docs/macos-app.md) · [CLI reference](docs/usage.md) · [Architecture](docs/architecture.md) · [Roadmap](docs/todo.md) · [MIT license](LICENSE)
