# ResearchRadar

**带着一个问题读几篇论文，点开引文，看看原文怎么说。**

用 ResearchRadar 精读一篇 PDF，用日报跟踪一个方向，或把读过的论文放在一起比较。
日常阅读用 macOS App，批量运行可用 CLI。

[English](README.md) · [看阅读器演示](#在正文旁边核对原文) · [阅读已发布的报告](https://sleepylgod.github.io/research-radar/archive/) · [订阅 RSS](https://sleepylgod.github.io/research-radar/archive/feed.xml)

<p align="center">
  <img src="docs/assets/research-radar-cover.jpg" width="100%" alt="雷达发现论文，正文标注连回原表中的一行，相关论文在右侧连成图谱。">
</p>

**[下载 v1.0.2](https://github.com/SleepyLGod/research-radar/releases/tag/v1.0.2)** · Apple Silicon，macOS 26 · [发布与升级说明](docs/releases/v1.0.2.md)

**仅本地签名，未经 Apple 公证。** 本机 Gatekeeper 评估结果为拒绝，macOS 可能阻止打开。[查看未验收项](docs/releases/v1.0.2.md#verification-limits)。
升级前请退出旧版，备份 App 和工作区。

**[v1.0.3 · 构建 12](docs/releases/v1.0.3.md) · 尚未发布**
同一篇论文有多个符合条件的明确版本时，日报优先选最新版。
即使链接变了，只要下载的 PDF 与已精读的文件逐字节相同，就不再占用精读名额。
实验缺少必要条件时，报告仍可保留单独通过核验的方法说明和局限。

## 在正文旁边核对原文

**和谁比，改进了什么，代价是什么？** 单篇报告有核心判断时，打开就能看到。
先看实验对照和局限，再点引文，回到方法里核对作者是怎么做的。

**哪些论文会被精读？**
日报会跳过当前主题下已有精读的论文版本，即使当时的日报只完成了一部分。
只收录过、还没精读的论文，以及新版本，仍可入选。想看新证据是否改变了原先的判断，再手动更新主题综述。

**召回率提高了，为什么任务还是会做错？** 找到一条记忆，不等于回答时用对了它。
把 *MemGuide* 和 *MINTEval* 放在一起读就能看出：只看 Recall@5 或任务总分，无法断定某道题错在哪一步。

在「论文 → 定向研究」选好论文，写下问题。先看回答和证据局限，再展开关键发现里的实验条件。
对某句话有疑问，就点开依据，在报告旁核对原文。

[![从两篇论文的定向研究展开 MemGuide 的依据，跳到第 5 页英文原句，再返回展开的位置。](docs/assets/focused-study.gif)](docs/assets/focused-study.png)

[高清回答截图](docs/assets/focused-study.png) · [从论文库直达正文和原文引句](docs/assets/reader.gif) · [阅读器截图](docs/assets/reader.png)

**手里已经有论文？** 粘贴 arXiv、OpenReview 或公开 PDF 链接，也可以选择本地 PDF。
同一主题下能确认是同一版本时，直接打开已有精读，不必再调用模型。
能定位到原表单元格时，正文旁会列出对应数值，方便核对指标和比较对象。

## 从菜单栏小窗到论文关系图

<p align="center">
  <a href="docs/assets/compact-zh.png"><img src="docs/assets/compact-zh.png" width="38%" alt="菜单栏小窗展示 Agent Memory 最新一期和精读论文入口。"></a>
  <a href="docs/assets/relations-zh.png"><img src="docs/assets/relations-zh.png" width="58%" alt="探索视图展示四篇论文，右侧可切换 MemGuide 与 MINTEval 之间的两条关系。"></a>
</p>

**今天有什么新论文？** 点开菜单栏小窗，扫一眼最新一期，切换主题，或者直接精读一篇。
在「论文 → 论文库」点标题直达最新精读，点时钟看历史版本。往期日报都在「概览 → 历史报告」。

**这两篇为什么值得一起读？** 在「探索」里，点分组看哪些论文有共同特征，点连线看具体比较。
比如，MemGuide 的评测尽量避开历史记录之间的冲突，MINTEval 却主动引入干扰。
先看清这个区别，再判断分数能不能直接比。

*工作台演示使用原生 App 回放已有材料，包括部分完成的报告。引文方便你查证，并不代表模型的推断已经独立核验。*

## 开始使用

| 入口 | 适用场景 |
| --- | --- |
| [App](https://github.com/SleepyLGod/research-radar/releases/download/v1.0.2/ResearchRadar-v1.0.2-macos26-arm64.dmg) | v1.0.2，需 Apple Silicon 和 macOS 26，自带 Python。仅本地签名，未经 Apple 公证。请先看[安装说明](docs/macos-app.zh-CN.md)和[校验值](docs/releases/v1.0.2.md)。 |
| [源码](docs/macos-app.zh-CN.md#从源码构建) | 自行构建，体验上面演示的工作台。 |
| [CLI](docs/usage.md#setup) | 需要 Git、Python 3.12+ 和 `uv`。CLI 与 App 各自保存设置。 |

### 用 CLI 生成第一份日报

按[安装说明](docs/usage.md#setup)初始化后，在 `config.yaml` 里改好检索词，
再[配置凭据](docs/usage.md#secrets)。默认由 DeepSeek 精读和中文写作，Tavily 补充网页搜索，
已登录的 Codex CLI 负责核验。若已改主题 ID，请把下面的 `example-topic` 换成对应名称。

```bash
uv run research-radar run daily \
  --topic example-topic \
  --config config.yaml \
  --root research-radar-data \
  --language zh --model-cache
```

成功后，在终端打印的 `Created run: <RUN_DIR>` 目录下打开 `daily.md` 或 `wechat.html`。
已有论文、不需要搜索？看[单篇精读命令](docs/usage.md#single-paper-run)。

## 哪些内容留在本地？

报告保存在你的电脑上。**本地保存不代表离线推理。** 搜索服务会收到查询，配置的模型可能收到论文内容，
包括从本地 PDF 提取的文本。调用可能产生费用。[模型选择](docs/providers.md) · [隐私说明](docs/security.md)

单篇精读只供本地阅读。
符合条件的部分完成日报可以在你明确确认后发邮件。
邮件标题标明「部分完成」，正文开头说明缺口。这类日报不会自动发送，也不会生成公众号草稿。

**从 v0.7 起，App 手动运行或重试只保存报告，不自动投递。** 可以从符合条件的报告页确认投递，或为定时任务选择渠道。
微信只生成**公众号草稿**，邮件会**实际发信**。

CLI 还可以[导出静态网站和 RSS](docs/usage.md#public-archive-and-rss)，或生成[供手动导入知乎的 Markdown](docs/usage.md#zhihu-manual-export)。

[App 入门](docs/macos-app.zh-CN.md) · [CLI 使用说明](docs/usage.md) · [架构](docs/architecture.md) · [路线图](docs/todo.md) · [MITNC-1.0 许可（MIT + NO CLAUDE）](LICENSE)
