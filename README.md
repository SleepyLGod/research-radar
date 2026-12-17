# ResearchRadar

**Follow a research topic. Read the papers. Check the evidence.**

ResearchRadar is a macOS app and CLI for keeping up with papers. Start with a question
you want to follow, or bring a PDF you already have. Read the brief, then open the
passage behind a claim without losing your place.

[简体中文](README.zh-CN.md) · [See the reader](#inside-the-reader) · [Browse published reports](https://sleepylgod.github.io/research-radar/archive/) · [RSS](https://sleepylgod.github.io/research-radar/archive/feed.xml)

<p align="center">
  <img src="docs/assets/research-radar-cover.jpg" width="100%" alt="A radar finds papers, a passage points to a table row, and related papers branch out from the page.">
</p>

## Inside the reader

**[New in v0.5.0](docs/releases/v0.5.0.md):** Organize papers around a research question, then follow a judgment back to the passages it cites.

How does a coding agent pick up where it left off? In this *SuperLocalMemory* brief,
**[1]** opens the authors’ description of the problem. **[2]** shows how the system
extracts patterns from past sessions. Close the panel to keep reading.

[![In a Chinese brief, switching from citation 1 to 2 brings up different English source passages alongside the text.](docs/assets/reader.gif)](docs/assets/reader.png)

[Full-resolution still](docs/assets/reader.png) · [Paper on arXiv](https://arxiv.org/abs/2604.04514v1)

**Have a PDF already?** Paste an arXiv, OpenReview or public PDF link, or choose a
local file. Reopen an exact match in the same topic without another model run.
When the evidence identifies the original table cells, the reader shows the values
alongside the discussion so you can check the metric and baseline.

## From the menu bar to a research map

<p align="center">
  <a href="docs/assets/compact-en.png"><img src="docs/assets/compact-en.png" width="38%" alt="Menu bar panel with the latest Agent Memory issue and a Read Paper shortcut."></a>
  <a href="docs/assets/relations-en.png"><img src="docs/assets/relations-en.png" width="58%" alt="Selecting the link between MemGuide and MemConflict opens the rationale and sources."></a>
</p>

**Check what’s new.** Open the menu bar panel to skim the latest issue, switch topics
or start a paper. The ledger distinguishes papers you’ve read in depth from search results.

**Why read these papers together?** Both discuss memory retrieval, but implementing a
reranker and diagnosing retrieval failures are different contributions. Organize saved
readings on demand, then select a link to inspect the reasoning and each paper’s evidence.
A connection does not mean the scores are comparable.

*Native windows captured offline. The graph replays a [hand-reviewed example](tests/fixtures/topic_knowledge_real_case.json)
from two papers, not a fresh model result.*

## Get started

| Entry point | What you need |
| --- | --- |
| [Download macOS v0.5.0](https://github.com/SleepyLGod/research-radar/releases/download/v0.5.0/ResearchRadar-v0.5.0-macos26-arm64.dmg) | Apple Silicon, macOS 26. Includes Python. Locally signed, not notarized. Read the [installation notes](docs/macos-app.md) and [checksum](docs/releases/v0.5.0.md). |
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
