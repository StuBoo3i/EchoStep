import { ref, onUnmounted } from 'vue'
import type { Clip } from './api'

export function playback(error: (s: string) => void) {
  const playing = ref('')
  const position = ref(0)
  let player: HTMLAudioElement | undefined
  function stop() {
    window.speechSynthesis?.cancel()
    player?.pause()
    player = undefined
    playing.value = ''
    position.value = 0
  }
  function play(clip: Clip) {
    const active = playing.value === clip.url
    stop()
    if (active) return
    playing.value = clip.url
    const audio = player = new Audio(clip.url)
    audio.ontimeupdate = () => { if (player === audio) position.value = audio.currentTime }
    audio.onended = () => { if (player === audio) stop() }
    audio.play().catch(() => { if (player === audio) { stop(); error('播放失败，请重新导入录音。') } })
  }
  function speak(text: string, rate: number) {
    const active = playing.value === text
    stop()
    if (active) return
    if (!window.speechSynthesis) return error('此浏览器不支持示范朗读。')
    const voice = new SpeechSynthesisUtterance(text)
    voice.lang = 'en-US'
    voice.rate = rate
    playing.value = text
    voice.onend = () => { if (playing.value === text) playing.value = '' }
    voice.onerror = e => {
      if (playing.value !== text || ['interrupted', 'canceled'].includes(e.error)) return
      playing.value = ''
      error('示范朗读不可用，请检查系统英语语音包。')
    }
    speechSynthesis.speak(voice)
  }
  onUnmounted(stop)
  return { play, speak, stop, playing, position }
}

export const bars = 92
export async function decode(data: Blob): Promise<Clip> {
  if (!data.size || data.size > 10 * 1024 * 1024) throw Error('请选择 10 MB 以内的非空录音。')
  const ctx = new AudioContext()
  try {
    const buffer = await ctx.decodeAudioData(await data.arrayBuffer())
    if (buffer.duration > 30.1) throw Error('录音超过 30 秒，请选择更短的音频。')
    const samples = buffer.getChannelData(0)
    const peaks = Array.from({length: bars}, (_, i) => {
      let peak = 0
      for (let j = Math.floor(i * samples.length / bars); j < (i + 1) * samples.length / bars; j += 5)
        peak = Math.max(peak, Math.abs(samples[j]))
      return peak
    })
    return {data, url: URL.createObjectURL(data), seconds: buffer.duration, peaks}
  } finally { void ctx.close() }
}
