# EchoStep

在 Windows 本机逐句练习英语。双击 **start.cmd**，等终端显示服务已启动后，用 Chrome 或 Edge 打开 [练习页](http://127.0.0.1:8765/)。保持终端开启，按 Ctrl+C 停止服务。首次从源码启动需要安装 uv、Node.js 和已登录的 Codex CLI。此目录已安装依赖并构建前端。

## 练习

1. 选择示例句，或点击「编辑文章」粘贴英文，点击「自动分句」，每行可手动调整。每句最多 500 字。
2. 点击「示范朗读」可切换语速。示范由浏览器语音合成提供，需可用的英语语音。浏览器所选语音可能使用网络服务。
3. 允许麦克风权限后录音，或上传音频。单次最多 30 秒、10 MB。优先使用 MP3、WAV 或 WebM，其他格式取决于浏览器解码支持。
4. 试听后点击「开始评测」。快速模式用一轮，精细模式另加一次不带原文的独立盲听。**提交会把本句和录音经 Codex CLI 发送至远端模型，消耗订阅额度。** 首次提交及每次精细评测前会提示。取消无法撤回已发送的内容。
5. 点击报告里的词听示范，点击练习点查看听感和纠正动作。重录后可以对比两次整句录音与同一词的建议。没有可靠的单词时间对齐，暂不做切片或打分。
6. 切换句子会清除当前和上一遍的录音。「结束练习」汇总每句最近一次的复练点。浏览器历史默认关闭，在设置中开启后仅将日期、句子和复练点存入 IndexedDB。清空历史不会清除当前练习。

## 连读与节奏

清晰的多词录音会先显示「连读与节奏」。即使所有单词都读对，也会按原文位置选出 1 至 3 个词组，分别说明听感、一个能马上尝试的动作和跟读示意。检查范围包括连读、弱读、辅音衔接、重音与节奏、意群停顿和语调。单词独读和整段听不清的录音不生成词组结论。

- 点击词组切换练习点。「听词组」使用浏览器语音合成朗读原词组，具体连读和重音由语音引擎决定。「整句原声」回放你的录音。
- 跟读示意中，‿ 表示连读，括号表示轻读，大写表示重读，竖线表示意群边界。例如 pick‿it‿UP 可先慢读，再把三个词连贯地读完，让 UP 更突出。标记只说明一种练法。
- 「自然，保持」不计入复练清单。「建议练习」「建议复听」「无法判断」会保留各自的标签。两遍录音命中相同词序范围和技巧时，可直接对照上一遍听感。强读、停顿等也可能服务于强调或语义。
- 精细模式先独立记录词间衔接和重音语调，再对照原文复核。第二轮与快速模式都可参考本机检测到的低能量区间。检测仅用于提示复听，不能确定词界或代替听辨。

导入旧报告时可省略 `flow`。新报告的 `flow` 数组最多包含三个对象，以下为单个对象的格式示例，原文为 Can you pick it up on the way home?，词序从零起算，含首尾。

```json
{
  "start": 2, "end": 4, "phrase": "pick it up", "skill": "linking", "status": "practice",
  "observation": "三个词分别起音，听到两次停顿。",
  "suggestion": "把两个尾辅音分别接到后面的元音上。",
  "practice": "pick‿it‿UP"
}
```

教学设计参考 British Council 的[弱读与节奏](https://www.teachingenglish.org.uk/professional-development/teachers/knowing-subject/connected-speech-part-1)及[连读与省音](https://www.teachingenglish.org.uk/professional-development/teachers/knowing-subject/connected-speech-part-2)。

## 技术边界

- Vue 3 和 TypeScript 构建成静态文件，由 FastAPI 同源提供。单用户、单进程，服务仅监听 127.0.0.1。请勿对公网开放。
- 后端以 FFmpeg 管道解码，检查时长、音量、削波和语音活动。使用 imageio-ffmpeg 附带的程序。检查只是初筛，噪声或不清晰录音仍可能被误判。
- 与 DESIGN.md 的原型不同，实测 Codex CLI 0.179.0 的 app-server 支持直接传入音频。每轮创建临时隔离会话，禁用模型工具，确认隔离标志和只读策略后才传入音频。检查消息中的音频项，校验 JSON 结构和单词位置。CLI 接口属于实验功能，未来变更可能导致评测不可用。此时仍能录音、回放和导入报告。
- 每轮评测超时 90 秒，一次运行一项，最多等待三项，不自动重试。任务结果在内存保留约 10 分钟。上传缓冲在请求结束后关闭，CLI 临时目录在本轮结束时移除。应用不写原始事件日志。上述措施不代表云端零留存。
- 「导入报告」只在本机校验，必须与当前句子完全相符。以下仅为 JSON 格式示例，非实测。反馈最多三个，wordIndex 从零开始，标点不计数，category 可为 focus、review 或 unclear。整段不清时 quality 设为 unclear，反馈数组留空。

```json
{
  "reference": "Try again.",
  "quality": "clear",
  "summary": "留意第二个词的重音。",
  "feedback": [{
    "wordIndex": 1, "word": "again", "ipa": "/əˈɡen/", "category": "review",
    "observation": "两个音节听起来一样重。",
    "suggestion": "读轻第一个音节。", "practice": "again → try again"
  }]
}
```

## 开发与验证

后端接口在 `backend/main.py`，音频、会话、报告校验分别在 `audio.py`、`evaluator.py`、`schemas.py`。前端入口在 `frontend/src/App.vue`，录音与报告组件在 `components/`，浏览器音频、练习记录、API 分别独立。原始设计和私人录音保留在根目录。

在项目根目录运行以下 PowerShell 命令。修改前端代码后重新构建并刷新浏览器，修改后端后重启服务。

```powershell
uv pip install -r backend/requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
uv pip install pytest httpx2
.venv\Scripts\python.exe -m pytest -q
.\start.cmd
```

自动化测试不发送录音。另用同一合成语音和同一句原文对照，在 pick、it 后分别插入约半秒停顿，快速评测与独立盲听均识别出两处中断，连贯版本未被标为需要纠正。这只验证了明显停顿的样例，未完成真人标注集的一致性、漏报率和误报率评估。三段私人录音仅用于本地解码检查。
