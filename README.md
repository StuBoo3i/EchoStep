# EchoStep

**逐句练英语，听清单词怎样连成一句话。** EchoStep 是一个在 Windows 本机运行的英语跟读应用。粘贴文章，听示范，录下自己的朗读，再根据中文反馈练习连读、弱读、重音和停顿。

[快速开始](#快速开始) · [试用示例报告](#试用示例报告) · [录音与隐私](#录音与隐私) · [开发与测试](#开发与测试)

> **Can you pick it up on the way home?**

两遍录音的单词都能听清。第一遍把 **pick it up** 连成了一组，第二遍在 **pick** 和 **it** 后分别停了一下。EchoStep 把这两处停顿标在词组里，同时保留了单词发音的独立判断。

下一遍可以先慢读 **pick‿it‿UP**，把 `pick` 末尾的 /k/ 接到 `it`，再顺着读到 `up`。回到整句时，听听中间的 `it` 是否还单独占了一拍。

![合成语音对照测试中，EchoStep 标出了 pick it up 的两处停顿，并展示前后两遍的不同听感](docs/connected-speech.png)

## 快速开始

准备好 Windows、[uv](https://docs.astral.sh/uv/)、[Node.js](https://nodejs.org/)（建议 24，含 npm）和 Chrome 或 Edge。使用下面的命令需要 Git，也可以从 GitHub 下载 ZIP，解压后双击 `start.cmd`。

```powershell
git clone https://github.com/StuBoo3i/EchoStep.git
Set-Location EchoStep
.\start.cmd
```

首次启动时，脚本会创建 Python 3.13 虚拟环境、安装依赖并构建前端。FFmpeg 随 Python 依赖提供。等终端显示服务已启动，打开 **[http://127.0.0.1:8765/](http://127.0.0.1:8765/)**。前后端共用这个地址。练习期间保持终端开启，按 `Ctrl+C` 停止服务。

**需要 AI 评测时**，先安装并登录 Codex CLI。下面使用本项目验证过的版本。已有可用版本时，直接检查登录状态即可。

```powershell
npm.cmd install -g @openai/codex@0.179.0
codex.cmd login
codex.cmd login status
```

安装后重新启动 EchoStep 并刷新页面。未配置 CLI 时，仍可录音、试听和导入报告。

> [!IMPORTANT]
> 提交评测会把当前句子和录音经 Codex CLI 发送至远端模型，消耗订阅额度。只想看看反馈效果，可以先导入示例。

## 试用示例报告

无需麦克风或模型调用。示例文件已包含在仓库中。

1. 在「编辑文章」里替换全部内容，粘贴下面这一句，保留问号。
   ```text
   Can you pick it up on the way home?
   ```
2. 点击「开始练习」，再点击「发音反馈」旁的「导入报告」，选取 [docs/example-report.json](docs/example-report.json)。
3. 在「连读与节奏」中切换词组，查看听感、练习动作和跟读提示。示例只包含文字反馈。要像截图中那样对比原声，需要自己连续录两遍。

## 练习自己的文章

1. **选一句。** 粘贴英文文章，点击「自动分句」，按需手动调整为每行一句。每句最多 500 个字符。
2. **听完再读。** 调整示范语速，允许麦克风录音，或上传 MP3、WAV、WebM 等浏览器可解码的文件。每段最多 30 秒、10 MB。
3. **试听并选择评测模式。** 日常练习用快速模式。遇到疑似漏读、弱读或词间断开时，可以用精细模式复核。

   | 模式 | 分析方式 | 每次提交 |
   | --- | --- | --- |
   | 快速 | 对照原文听录音，同时检查词组和单词 | 1 轮 |
   | 精细 | 先独立盲听，记录听到的词、衔接和韵律，再结合原文复核 | 2 轮，录音发送两次 |

4. **挑一个动作重读。** 清晰的多词录音会显示 1 至 3 个词组，覆盖连读、弱读、辅音衔接、重音节奏、意群停顿或语调。点击「听词组」听合成示范，点击「整句原声」回听自己。跟读提示中，`‿` 表示连读，括号表示轻读，大写表示重读，`|` 表示意群分界。
5. **对比两遍。** 留在同一句重新录音。两遍命中相同词序范围和技巧时，页面会并列展示听感。点击「结束练习」查看每句最近一次的复练点，标为「自然，保持」的词组不会进入清单。

## 录音与隐私

| 环节 | 数据去向 |
| --- | --- |
| 录音与回放 | 浏览器保留当前和上一遍录音，切换句子或刷新页面会清除。示范朗读使用浏览器语音引擎，部分语音可能联网。 |
| AI 评测 | 首次提交和每次精细评测前会提示。取消可以停止后续处理，已发送的内容无法撤回，云端可能留存数据。 |
| 任务结果 | 本机服务在内存中缓存约 10 分钟。每轮评测超时 90 秒，失败后不会自动重试。 |
| 练习记录 | 默认关闭。可在「设置」中开启，仅将日期、句子和复练点写入当前浏览器的 IndexedDB。关闭后可在「练习记录」中手动清空旧记录。 |

本项目按单人本机使用设计，只监听 `127.0.0.1`。请勿直接暴露到公网。

## 常见问题

**页面显示「仅本地练习」，或评测提示隔离不可用？**

在 PowerShell 运行 `codex.cmd --version` 和 `codex.cmd login status`，检查安装与登录。项目依赖 Codex CLI 的实验性 `app-server` 接口。无法确认隔离会话时，本轮不会发送音频。可以继续使用本地练习和报告导入。

**为什么单词全是绿色，词组仍提示练习？**

单词辨音与词组衔接分别判断。低音量区间只帮助定位可能的停顿，强调、换气和自然弱读也会改变节奏。遇到「建议复听」或「无法判断」，先回放原声，再决定是否重录。

**示范朗读没有声音？**

检查浏览器能否播放音频，以及系统是否安装英语语音。词组示范使用原文合成，具体重音和连读取决于语音引擎。

## 开发与测试

前端使用 Vue 3、TypeScript 和 Vite，构建后由 FastAPI 同源提供。先运行一次 `start.cmd` 完成安装。之后可在项目根目录的 PowerShell 中按需执行以下命令。

```powershell
# 修改前端后重新构建，再刷新浏览器
npm.cmd --prefix frontend run build

# 安装测试依赖，运行离线测试
uv pip install pytest httpx2
.\.venv\Scripts\python.exe -m pytest -q
```

修改后端或评测提示词后，停止并重新启动服务。

| 模块 | 入口 |
| --- | --- |
| 练习流程与反馈 | [App.vue](frontend/src/App.vue) · [词组反馈](frontend/src/components/PhraseFlow.vue) · [单词反馈](frontend/src/components/Feedback.vue) |
| 接口与音频处理 | [任务队列](backend/main.py) · [音频解码与信号检查](backend/audio.py) |
| 评测与校验 | [CLI 隔离会话](backend/evaluator.py) · [评测提示词](backend/pronunciation.md) · [报告结构](backend/schemas.py) |
| 设计与验证 | [初版设计](DESIGN.md) · [离线测试](tests/test_echostep.py) |

<details>
<summary>自定义 JSON 报告</summary>

以[示例报告](docs/example-report.json)为模板。文件最多 32,000 字节，`reference` 必须与当前句子完全一致。单词从 0 开始编号，标点不单独计数。

- `flow` 最多 3 个词组。`start` 和 `end` 包含首尾两个词。例如示例中的 `pick it up` 对应 2 到 4。旧报告可以省略 `flow`。
- `feedback` 最多 3 个单词练习点，每个位置只出现一次。`category` 可为 `focus`、`review` 或 `unclear`。导入时会核对词组和单词的原文位置。
- 整段音频无法判断时，设置 `quality` 为 `unclear`，将两个数组留空，在 `summary` 中写明重录建议。

</details>

**验证范围**　本文截图来自合成语音测试。连续朗读与人为插入两次约半秒停顿的版本产生了不同反馈。真人口音和细微音变的识别准确率尚未系统评估。当前版本提供练习建议和整句回放，未提供百分制评分或单词级录音切片。

教学参考来自 British Council 的[弱读与节奏](https://www.teachingenglish.org.uk/professional-development/teachers/knowing-subject/connected-speech-part-1)和[连读与省音](https://www.teachingenglish.org.uk/professional-development/teachers/knowing-subject/connected-speech-part-2)。
