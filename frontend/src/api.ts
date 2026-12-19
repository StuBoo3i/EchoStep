export interface Point {
  wordIndex: number
  word: string
  ipa: string
  category: 'review' | 'focus' | 'unclear'
  observation: string
  suggestion: string
  practice: string
}
export interface Phrase extends Pick<Point, 'observation' | 'suggestion' | 'practice'> {
  start: number
  end: number
  phrase: string
  skill: 'linking' | 'weak_form' | 'consonants' | 'stress' | 'phrasing' | 'intonation'
  status: 'natural' | 'practice' | 'review' | 'unclear'
}
export interface Report {
  quality: 'clear' | 'unclear'
  reference: string
  summary: string
  feedback: Point[]
  flow: Phrase[]
  blind?: {transcript: string, hearing: string, transitions: string, prosody: string}
}
export type Clip = { url: string, data: Blob, seconds: number, peaks: number[], report?: Report }

let token = ''
async function request(path: string, init: RequestInit = {}) {
  const res = await fetch('/api/' + path, {
    ...init, headers: { 'X-Session': token, ...init.headers }
  })
  const body = await res.json()
  if (!res.ok) throw Error(typeof body.detail === 'string' ? body.detail : '请检查录音或报告格式。')
  return body
}
export async function connect() {
  const session = await request('session')
  token = session.token
  return !!session.cli
}
export async function evaluate(clip: Clip, reference: string, practice: string,
                               detailed: boolean, signal: AbortSignal, progress: (s: string) => void) {
  const form = new FormData()
  form.append('audio', clip.data, 'recording')
  form.append('reference', reference)
  const query = new URLSearchParams({ practice, key: crypto.randomUUID(), detailed: String(detailed) })
  const { id } = await request('attempts?' + query, { method: 'POST', body: form })
  const path = 'attempts/' + id
  try {
    while (!signal.aborted) {
      const job = await request(path, {signal})
      if (job.status === 'completed') return job.result as Report
      if (job.status === 'failed' || job.status === 'cancelled') throw Error(job.error || '已取消')
      progress(job.status === 'queued' ? '排队中' : detailed ? '盲听与复核中' : '正在分析发音')
      await new Promise(resolve => setTimeout(resolve, 1000))
    }
    throw Error('已取消')
  } finally {
    if (signal.aborted) void request(path, {method: 'DELETE', keepalive: true}).catch(() => {})
  }
}

export async function importReport(file: File, reference: string): Promise<Report> {
  if (file.size > 32000) throw Error('报告过大。')
  const {quality, summary, feedback, flow, reference: target} = JSON.parse(await file.text())
  if (target !== reference) throw Error('报告原文与当前句子不同。')
  return request('import', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({reference, report: {quality, summary, feedback, flow}})
  })
}
