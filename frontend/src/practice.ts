import { get, update, del } from 'idb-keyval'
import type { Report } from './api'

export const sample = [
  'The morning air is fresh and cool.',
  'I walk along the quiet river.',
  'Birds are singing in the trees.',
  'The sun rises slowly over the hills.',
  'A gentle breeze brushes my face.',
  'I take a deep breath and smile.',
  'It feels good to start the day this way.',
  'Every morning brings a new beginning.'
]
export const labels = {focus: '重点练习', review: '建议复听', unclear: '无法判断'}
export const skills = {
  linking: '连读', weak_form: '弱读', consonants: '辅音衔接',
  stress: '重音与节奏', phrasing: '意群与停顿', intonation: '语调'
}
export const flowLabels = {natural: '自然，保持', practice: '建议练习', review: '建议复听', unclear: '无法判断'}
export const wordPattern = /[a-zA-Z0-9]+(?:['’\-][a-zA-Z0-9]+)*/g

export function split(text: string) {
  const segmenter = new Intl.Segmenter('en', {granularity: 'sentence'})
  return Array.from(segmenter.segment(text), s => s.segment.trim()).filter(Boolean)
}

export type Entry = { date: number, sentence: string, points: string[] }
export function entry(report: Report): Entry {
  const points = report.flow.filter(p => p.status !== 'natural')
    .map(p => `${skills[p.skill]} · ${p.phrase}（${flowLabels[p.status]}）${p.suggestion}`)
  points.push(...report.feedback.map(p => p.word + ' · ' + p.suggestion))
  if (report.quality === 'unclear') points.push('请重新录音')
  return {date: Date.now(), sentence: report.reference, points}
}
const key = 'echostep-practice'
export const history = {
  load: async (): Promise<Entry[]> => await get(key) || [],
  save: (item: Entry) => update<Entry[]>(key, old => [item, ...old || []]),
  clear: () => del(key)
}
