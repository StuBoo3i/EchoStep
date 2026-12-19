<script setup lang="ts">
import { computed, ref } from 'vue'
import { AudioLines, FileInput, Volume2, Play, CheckCircle2 } from '@lucide/vue'
import type { Clip, Report } from '../api'
import { labels, wordPattern } from '../practice'
import PhraseFlow from './PhraseFlow.vue'
const props = defineProps<{report?: Report, previous?: Clip, clip?: Clip, locked: boolean}>()
const emit = defineEmits<{play:[Clip], speak:[string], import:[File]}>()
const picker = ref<HTMLInputElement>()
const selected = ref(0)
const active = computed(() => props.report?.feedback[selected.value])
const last = computed(() => props.previous?.report?.feedback.find(p => p.wordIndex === active.value?.wordIndex))
const pieces = computed(() => {
  let n = -1
  return props.report?.reference.split(new RegExp('(' + wordPattern.source + ')','g')).map((text,i) => {
    const index = i % 2 ? ++n : -1
    const point = props.report!.feedback.findIndex(p => p.wordIndex === index)
    return { text, point, isWord: index >= 0 }
  })
})
</script>
<template>
  <section class="panel feedback">
    <div class="row">
      <h2><AudioLines/>发音反馈</h2>
      <input ref="picker" type="file" accept=".json" hidden
             @change="picker?.files?.[0] && emit('import', picker.files[0]); picker!.value=''">
      <button class="link muted" :disabled="locked" @click="picker?.click()"><FileInput/>导入报告</button>
    </div>
    <p v-if="!report" class="muted">{{previous ? '本次评测完成后，可对比上一遍的发音。' : '提交录音后，查看连读、弱读、重音节奏和逐词发音建议。'}}</p>
    <template v-else>
      <p class="summary">{{report.summary}}</p>
      <PhraseFlow v-if="report.flow?.length" :points="report.flow" :previous="previous"
        :clip="clip" :locked="locked" @play="emit('play',$event)" @speak="emit('speak',$event)"/>
      <h3 v-if="report.quality==='clear'">单词发音</h3>
      <div class="words">
        <template v-for="(piece,i) in pieces" :key="i">
          <button v-if="piece.isWord" :disabled="locked"
            :class="report.feedback[piece.point]?.category || (report.quality === 'clear' ? 'clear' : 'unclear')"
            @click="piece.point >= 0 && (selected=piece.point); emit('speak',piece.text)">{{piece.text}}</button>
          <span v-else>{{piece.text}}</span>
        </template>
      </div>
      <div class="flex wrap">
        <span v-if="report.quality==='clear'" class="clear tag"><CheckCircle2/>{{report.feedback.length ? '绿色词未发现明显问题' : '单词发音未发现明显问题'}}</span>
        <span v-else class="unclear tag">录音不清，请重录</span>
        <button v-for="(point,i) in report.feedback" :key="point.wordIndex" class="tag" :class="[point.category,{current:i===selected}]" @click="selected=i">{{point.word}} · {{labels[point.category]}}</button>
      </div>
      <div v-if="active" class="point">
        <h3>{{active.word}} <small>{{active.ipa}}</small><button class="link" :disabled="locked" @click="emit('speak',active.word)"><Volume2/>听示范</button></h3>
        <p>听感　{{active.observation}}</p><p>建议　{{active.suggestion}}</p><p>跟读　{{active.practice}}</p>
      </div>
      <details v-if="report.blind"><summary>独立盲听记录</summary>
        <p>{{report.blind.transcript}}</p><p>辨音　{{report.blind.hearing}}</p>
        <p>衔接　{{report.blind.transitions}}</p><p>韵律　{{report.blind.prosody}}</p>
      </details>
    </template>
    <div class="compare" v-if="previous && clip">
      <div v-for="(take,i) in [previous,clip]" :key="take.url">
        <button class="link" :disabled="locked" @click="emit('play',take)"><Play/>{{i ? '这一遍' : '上一遍'}}</button>
        <p>{{!take.report ? '尚未评测' : active ? (i ? active : last)?.suggestion || '该词暂无对应建议' : take.report.summary}}</p>
      </div>
    </div>
  </section>
</template>
