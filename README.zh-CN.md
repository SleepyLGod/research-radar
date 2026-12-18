# ResearchRadar

**带着一个问题读几篇论文，沿着每条判断核对原文。**

ResearchRadar 是一款 macOS 研究工具，也可以在命令行使用。你可以持续跟踪一个研究方向，
也可以从一篇 PDF 开始。在 Mac 工作台里，把读过的论文放在一起比较，随时回到原文查证。

[English](README.md) · [看阅读器演示](#在正文旁边核对原文) · [阅读已发布的报告](https://sleepylgod.github.io/research-radar/archive/) · [订阅 RSS](https://sleepylgod.github.io/research-radar/archive/feed.xml)

<p align="center">
  <img src="docs/assets/research-radar-cover.jpg" width="100%" alt="雷达发现论文，正文标注连回原表中的一行，相关论文在右侧连成图谱。">
</p>

## 在正文旁边核对原文

**检索召回更高，为什么任务仍然做错？** 找到更多相关记忆，也可能漏掉那条改变答案的更新。
把 *MemGuide* 和 *MINTEval* 放在一起读，能看出应该排查哪些环节。但只看平均分，还不能断定某道题错在哪一步。

**[下载 Mac 版 v0.6.0](https://github.com/SleepyLGod/research-radar/releases/tag/v0.6.0)** · Apple Silicon，macOS 26。[签名与升级说明](docs/releases/v0.6.0.md)。
在「论文 → 定向研究」里勾选具体版本，写下问题，选择本次模型。
结果单独保存，不覆盖全主题综述。点开依据，核对原句，返回时接着读。

[![从两篇论文的定向研究展开 MemGuide 的依据，跳到第 5 页英文原句，再返回展开的位置。](docs/assets/focused-study.gif)](docs/assets/focused-study.png)

[高清回答截图](docs/assets/focused-study.png) · [单篇引文切换演示](docs/assets/reader.gif) · [阅读器截图](docs/assets/reader.png)

**手里已经有论文？** 粘贴 arXiv、OpenReview 或公开 PDF 链接，也可以选择本地 PDF。
同一主题下能确认是同一版本时，直接打开已有精读，不必再调用模型。
能定位到原表单元格时，正文旁会列出对应数值，方便核对指标和比较对象。

## 从菜单栏小窗到论文关系图

<p align="center">
  <a href="docs/assets/compact-zh.png"><img src="docs/assets/compact-zh.png" width="38%" alt="菜单栏小窗展示 Agent Memory 最新一期和精读论文入口。"></a>
  <a href="docs/assets/relations-zh.png"><img src="docs/assets/relations-zh.png" width="58%" alt="探索视图展示四篇论文，右侧可切换 MemGuide 与 MINTEval 之间的两条关系。"></a>
</p>

**今天有什么新论文？** 点开菜单栏小窗，扫一眼最新一期，切换主题，或者直接精读一篇。
打开论文账本，还能分清哪些只是搜到了，哪些已经有精读。

**这两篇为什么值得一起读？** 在「探索」里，点分组看哪些论文有共同特征，点连线看具体比较。
比如，MemGuide 的评测尽量避开历史记录之间的冲突，MINTEval 却主动引入干扰。
先看清这个区别，再判断分数能不能直接比。

*定向研究和探索画面来自原生 App 对已保存结果的离线回放。引文方便你核对模型的推断，并不代表推断已经独立核验。*

## 开始使用

| 入口 | 适用场景 |
| --- | --- |
| [App](https://github.com/SleepyLGod/research-radar/releases/download/v0.6.0/ResearchRadar-v0.6.0-macos26-arm64.dmg) | v0.6.0，需 Apple Silicon 和 macOS 26，自带 Python。仅本地签名，未经 Apple 公证。请先看[安装说明](docs/macos-app.zh-CN.md)和[校验值](docs/releases/v0.6.0.md)。 |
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

单篇精读只供本地阅读。结构化中文日报中，如果只有部分论文通过终审，App 可以保留这些论文供阅读，
并说明哪些没能纳入。这种部分日报不能投递。

投递默认关闭。符合条件的日报可以生成**微信公众号草稿**；启用私人邮件后会**实际发信**。
CLI 还可以[导出静态网站和 RSS](docs/usage.md#public-archive-and-rss)，或生成[供手动导入知乎的 Markdown](docs/usage.md#zhihu-manual-export)。

[App 入门](docs/macos-app.zh-CN.md) · [CLI 使用说明](docs/usage.md) · [架构](docs/architecture.md) · [路线图](docs/todo.md) · [MIT 许可](LICENSE)
