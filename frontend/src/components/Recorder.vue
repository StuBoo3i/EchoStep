<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import { Mic, Square, Upload, Play, Pause, Sparkles, RotateCcw, LoaderCircle } from '@lucide/vue'
import { bars, decode } from '../audio'
import type { Clip } from '../api'

const props = defineProps<{
  clip?: Clip, playing: boolean, position: number, progress: string, offline: boolean
}>()
const emit = defineEmits<{
  start: [], play: [], recorded: [Clip], error: [string], submit: [], cancel: []
}>()
const detailed = defineModel<boolean>('detailed', {required: true})
const busy = defineModel<boolean>('busy', {required: true})
const picker = ref<HTMLInputElement>()
const recording = ref(false)
const time = ref(0)
const live = ref<number[]>([])
const idle = Array.from({length: bars}, (_, i) => .04 + .24 * Math.sin(i * 3.8) ** 2 * Math.cos(i / 8) ** 2)
const peaks = computed(() => recording.value ? live.value : props.clip?.peaks || idle)
const seconds = computed(() => recording.value ? time.value : props.playing ? props.position : props.clip?.seconds || 0)
let recorder: MediaRecorder | undefined
let timer: number
let stream: MediaStream | undefined
let context: AudioContext | undefined
let disposed = false

function release() {
  clearInterval(timer)
  recording.value = false
  stream?.getTracks().forEach(track => track.stop())
  void context?.close()
  context = undefined
}
onUnmounted(() => { disposed = true; release() })

async function load(data: Blob) {
  busy.value = true
  emit('start')
  try {
    const clip = await decode(data)
    if (disposed) URL.revokeObjectURL(clip.url)
    else emit('recorded', clip)
  } catch (e) { emit('error', e instanceof DOMException ? '无法读取音频，请尝试其他文件。' : String((e as Error).message)) }
  finally { busy.value = false }
}

async function record() {
  if (recording.value) { recorder?.stop(); release(); return }
  busy.value = true
  emit('start')
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    if (disposed) return release()
    context = new AudioContext()
    const meter = context.createAnalyser()
    meter.fftSize = 1024
    context.createMediaStreamSource(stream).connect(meter)
    const values = new Float32Array(meter.fftSize)
    recorder = new MediaRecorder(stream)
    const chunks: Blob[] = []
    recorder.ondataavailable = event => chunks.push(event.data)
    recorder.onstop = () => {
      release()
      if (!disposed) void load(new Blob(chunks, {type: recorder!.mimeType}))
    }
    live.value = Array(bars).fill(0)
    time.value = 0
    recorder.start()
    recording.value = true
    const start = performance.now()
    timer = window.setInterval(() => {
      time.value = (performance.now() - start) / 1000
      meter.getFloatTimeDomainData(values)
      live.value = [...live.value.slice(1), Math.max(...values) * 2]
      if (time.value >= 29.9) void record()
    }, 60)
  } catch {
    release()
    busy.value = false
    emit('error', '无法使用麦克风，请检查浏览器录音权限，或上传已有录音。')
  }
}
</script>

<template>
  <div class="recorder">
    <div class="meter" :class="{ready: clip || recording, live: recording}">
      <i v-for="(v,i) in peaks" :key="i" :class="{passed: playing && i / bars < position / clip!.seconds}"
         :style="{height: 4 + Math.min(v * 55, 48) + 'px'}"></i>
    </div>
    <div class="timer" :class="{red: recording}">00:{{ String(Math.floor(seconds)).padStart(2,'0') }}</div>
    <div class="controls">
      <input hidden type="file" ref="picker" accept="audio/*,.webm,.m4a"
        @change="picker?.files?.[0] && load(picker.files[0]); picker!.value = ''">
      <button class="minor" :disabled="busy || !!progress" @click="picker?.click()"><Upload/>上传音频</button>
      <button class="record" :class="{stop:recording}" @click="record" :disabled="!!progress || (busy && !recording)">
        <Square v-if="recording" fill="currentColor"/><RotateCcw v-else-if="clip"/><Mic v-else/>
        {{ recording ? '停止录音' : clip ? '重新录音' : '开始录音' }}
      </button>
      <button class="minor" :disabled="!clip || busy" @click="emit('play')"><Pause v-if="playing"/><Play v-else/>{{ playing ? '停止试听' : '试听录音' }}</button>
    </div>
  </div>
  <div class="assess">
    <div class="segmented">
      <button :class="{selected:!detailed}" :disabled="!!progress" @click="detailed=false">快速评测</button>
      <button :class="{selected:detailed}" :disabled="!!progress" @click="detailed=true" title="先独立盲听，再对照原文复核">精细评测</button>
    </div>
    <button v-if="progress" class="outline" @click="emit('cancel')"><LoaderCircle class="spin"/>{{progress}} · 取消</button>
    <button v-else class="primary" @click="emit('submit')" :disabled="!clip || busy || offline"><Sparkles/>开始评测</button>
  </div>
</template>
