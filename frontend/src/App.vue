<script setup lang="ts">
import { computed, ref, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { BookOpen, History, Settings, FilePenLine, Flag, ChevronLeft, ChevronRight, Volume2,
  ListMusic, Check, X, AudioLines, Pause, ChevronDown, CheckCircle2, Trash2 } from '@lucide/vue'
import Recorder from './components/Recorder.vue'
import Feedback from './components/Feedback.vue'
import { connect, evaluate, importReport, type Clip, type Report } from './api'
import { sample, wordPattern, history, entry, split, type Entry } from './practice'
import { playback } from './audio'

const sentences = ref(sample), index = ref(0)
const sentence = computed(() => sentences.value[index.value])
const practice = ref(crypto.randomUUID())
const clip = ref<Clip>(), previous = ref<Clip>(), report = ref<Report>()
const progress = ref(''), error = ref(''), busy = ref(false), online = ref(false), cli = ref(false)
const locked = computed(() => busy.value || !!progress.value)
const detailed = ref(false), rate = ref(1)
const saving = ref(localStorage.getItem('saveHistory') === 'true')
const results = ref<Record<number, Entry>>({})
const done = computed(() => Object.keys(results.value).length)
const attempts = ref(0), saved = ref<Entry[]>([])
const days = computed(() => new Set(saved.value.map(s => new Date(s.date).toDateString())).size)
const unique = computed(() => new Set(saved.value.map(s => s.sentence)).size)
const dialog = ref<HTMLDialogElement>(), modal = ref(''), draft = ref(''), invalid = ref('')
const {play, speak, playing, position, stop} = playback(s => error.value = s)
let controller: AbortController | undefined
let consent = false
watch(saving, value => localStorage.setItem('saveHistory', String(value)))
onMounted(async () => {
  try { cli.value = await connect(); online.value = true }
  catch { error.value = '本地服务连接失败，请重启服务并刷新页面。' }
})

async function open(name: string) {
  stop()
  invalid.value = ''
  modal.value = name
  if (name === '编辑文章') draft.value = sentences.value.join('\n')
  dialog.value?.showModal()
  if (name === '练习记录') {
    try { saved.value = await history.load() }
    catch { invalid.value = '浏览器无法读取本地练习记录。' }
  }
}
function close() { dialog.value?.close(); modal.value = '' }
function clearTakes() {
  stop()
  for (const take of [clip.value, previous.value]) if (take) URL.revokeObjectURL(take.url)
  previous.value = clip.value = report.value = undefined
  error.value = ''
}
function change(i: number, article?: string[]) {
  if (locked.value || (!article && i === index.value)) return
  if ((clip.value || report.value) && !confirm('切换后将清除当前录音和报告详情，继续吗？')) return
  clearTakes()
  if (article) {
    sentences.value = article
    practice.value = crypto.randomUUID()
    results.value = {}
    attempts.value = 0
  }
  index.value = i
  close()
}
function applyText() {
  const lines = draft.value.split('\n').map(s=>s.trim()).filter(Boolean)
  if (!lines.length || lines.some(s => s.length > 500 || !s.match(wordPattern))) {
    invalid.value = '每行需要包含英文或数字，单句不超过 500 字。'
    return
  }
  change(0, lines)
}
function recorded(next: Clip) {
  if (previous.value) URL.revokeObjectURL(previous.value.url)
  previous.value = clip.value
  clip.value = next
  report.value = undefined
}
async function complete(result: Report) {
  report.value = result
  if (clip.value) clip.value.report = result
  const item = entry(result)
  results.value[index.value] = item
  attempts.value++
  await nextTick()
  document.querySelector('.feedback')?.scrollIntoView({behavior: 'smooth', block: 'nearest'})
  if (saving.value) {
    try { await history.save(item) }
    catch { error.value = '浏览器无法保存本次记录，报告仍可查看。' }
  }
}
async function submit() {
  if (!clip.value || locked.value) return
  if (!consent || detailed.value) return open('确认远程评测')
  await run()
}
async function run() {
  close()
  stop()
  consent = true
  controller = new AbortController()
  const { signal } = controller
  error.value = ''
  progress.value = '提交中'
  try {
    const result = await evaluate(clip.value!, sentence.value, practice.value, detailed.value,
      signal, msg => { if (!signal.aborted) progress.value = msg })
    if (!signal.aborted) await complete(result)
  } catch (e) {
    if (!signal.aborted) error.value = (e as Error).message || '评测失败，请重试。'
  } finally { progress.value = ''; controller = undefined }
}
async function loadReport(file: File) {
  busy.value = true
  error.value = ''
  try { await complete(await importReport(file, sentence.value)) }
  catch (e) { error.value = e instanceof SyntaxError ? '请导入 JSON 报告。' : (e as Error).message }
  finally { busy.value = false }
}
async function erase() {
  if (!confirm('清空此浏览器中的所有练习记录？')) return
  await history.clear()
  saved.value = []
}
function cancel() { controller?.abort(); error.value = '已取消，已经发送的内容无法撤回。' }
onUnmounted(() => { controller?.abort(); clearTakes() })
</script>

<template>
  <header><nav>
    <strong class="brand"><img src="/wave.svg" alt="">EchoStep</strong>
    <button class="nav active" @click="close"><BookOpen/>朗读练习</button>
    <button class="nav" :disabled="locked" @click="open('练习记录')"><History/>练习记录</button>
    <span class="connection" :class="{off:!cli}"><i/>{{!online?'服务未连接':cli?'本地服务已连接':'仅本地练习'}}</span>
    <button class="icon" aria-label="设置" :disabled="locked" @click="open('设置')"><Settings/></button>
  </nav></header>
  <main>
    <div class="row heading">
      <h1>朗读练习</h1>
      <div class="flex">
        <button class="outline" :disabled="locked" @click="open('编辑文章')"><FilePenLine/>编辑文章</button>
        <button class="outline" :disabled="locked" @click="open('练习总结')"><Flag/>结束练习</button>
      </div>
    </div>
    <div class="layout">
      <div class="left">
        <section class="panel studio">
          <div class="reader">
            <div class="row">
              <span class="count"><BookOpen/>第 {{index+1}} / {{sentences.length}} 句</span>
              <div class="flex">
                <button class="arrow" aria-label="上一句" :disabled="locked || !index" @click="change(index-1)"><ChevronLeft/></button>
                <button class="arrow" aria-label="下一句" :disabled="locked || index===sentences.length-1" @click="change(index+1)"><ChevronRight/></button>
              </div>
            </div>
            <div class="sentence" :class="{long:sentence.length>60}" lang="en">{{sentence}}</div>
            <div class="demo">
              <button :disabled="busy" @click="speak(sentence,rate)"><Pause v-if="playing===sentence"/><Volume2 v-else/>{{playing===sentence?'停止示范':'示范朗读'}}</button>
              <label>{{rate}}×<ChevronDown/><select aria-label="朗读速度" v-model="rate">
                <option v-for="n in [0.6,0.8,1,1.2]" :key="n" :value="n">{{n}}×</option>
              </select></label>
            </div>
          </div>
          <Recorder :clip="clip" :playing="!!clip && playing===clip.url" :position="position"
            v-model:busy="busy" v-model:detailed="detailed" :progress="progress" :offline="!cli"
            @start="stop(); error=''" @error="error=$event" @recorded="recorded"
            @submit="submit" @cancel="cancel" @play="play(clip!)"/>
        </section>
        <div role="alert" v-if="error" class="notice">{{error}}<button class="icon" aria-label="关闭提示" @click="error=''"><X/></button></div>
        <Feedback :key="attempts" :report="report" :clip="clip" :previous="previous" :locked="locked"
          @play="play" @speak="speak($event,rate)" @import="loadReport"/>
      </div>
      <aside class="panel">
        <div class="row"><h2><ListMusic/>句子列表</h2><span class="muted">{{done}} / {{sentences.length}} 已练</span></div>
        <progress :max="sentences.length" :value="done" aria-label="练习进度"/>
        <div class="sentences">
          <button v-for="(line,i) in sentences" :key="i" :disabled="locked" :class="{chosen:index===i}" @click="change(i)">
            <span class="number"><Check v-if="results[i]"/><template v-else>{{String(i+1).padStart(2,'0')}}</template></span>
            <span lang="en">{{line}}</span><AudioLines v-if="index===i"/>
          </button>
        </div>
      </aside>
    </div>
  </main>

  <dialog ref="dialog" @close="modal=''">
    <div class="row"><h2>{{modal}}</h2><button class="icon" aria-label="关闭" @click="close"><X/></button></div>
    <template v-if="modal==='编辑文章'">
      <p>粘贴英文文章，点击自动分句后可手动调整。每行一句，最多 500 字。</p>
      <textarea v-model="draft" aria-label="练习原文" rows="9" @paste="invalid=''"></textarea>
      <div class="row"><button class="link" @click="draft=sample.join('\n')">恢复示例</button>
        <div class="flex"><button class="outline" @click="draft=split(draft).join('\n')">自动分句</button>
        <button class="primary" @click="applyText">开始练习</button></div>
      </div>
    </template>
    <template v-if="modal==='确认远程评测'">
      <p>将通过 Codex CLI 把当前句子和录音发送到远端模型，会消耗订阅额度。云端可能留存数据，发送后无法撤回。</p>
      <p>{{detailed?'精细评测会先独立盲听，再结合原文复核，共发送两次音频。':'快速评测发送一次。本页后续快速评测将直接提交。'}}</p>
      <div class="flex end"><button class="outline" @click="close">取消</button><button class="primary" @click="run">同意并评测</button></div>
    </template>
    <template v-if="modal==='设置'">
      <label class="flex"><input type="checkbox" v-model="saving">在此浏览器保存练习记录</label>
      <p>仅保存日期、句子和复练点，不保存录音。关闭后旧记录仍可手动清空。</p>
      <label class="flex"><input type="checkbox" v-model="detailed">使用精细评测</label>
      <p>先盲听，再对照原文，两次独立分析会消耗更多时间和额度。</p>
      <p>示范由浏览器英语语音合成。录音每段最多 30 秒、10 MB。模型建议仅供练习参考。</p>
    </template>
    <template v-if="modal==='练习总结' || modal==='练习记录'">
      <p v-if="modal==='练习总结'">本次已练 {{done}} / {{sentences.length}} 句，完成 {{attempts}} 次评测。以下保留每句最近一次的练习建议。</p>
      <template v-else>
        <p v-if="!saving">自动保存已关闭，可在设置中开启。</p>
        <p v-if="!saved.length">暂无本地练习记录。</p>
        <div v-else class="row">
          <span>{{days}} 天 · {{unique}} 个句子 · {{saved.length}} 次练习</span>
          <button class="link" @click="erase"><Trash2/>清空记录</button>
        </div>
      </template>
      <article v-for="(item,i) in modal==='练习记录'?saved:results" :key="i">
        <small>{{new Date(item.date).toLocaleString()}}</small>
        <h3>{{item.sentence}}</h3>
        <p v-for="point in item.points" :key="point">{{point}}</p>
        <p v-if="!item.points.length" class="flex"><CheckCircle2/>未发现明显问题</p>
        <button class="link" @click="modal==='练习记录'?change(0,[item.sentence]):Number(i)===index?close():change(Number(i))">再练这句</button>
      </article>
      <button v-if="modal==='练习总结'" class="primary" @click="change(0,sentences)">结束并重新开始</button>
    </template>
    <p role="alert" v-if="invalid" class="red">{{invalid}}</p>
  </dialog>
</template>
