<script setup lang="ts">
import { computed, ref } from 'vue'
import { Volume2, Play } from '@lucide/vue'
import type { Clip, Phrase } from '../api'
import { flowLabels, skills } from '../practice'

const props = defineProps<{points: Phrase[], previous?: Clip, clip?: Clip, locked: boolean}>()
const emit = defineEmits<{speak:[string], play:[Clip]}>()
const selected = ref(0)
const current = computed(() => props.points[selected.value])
const last = computed(() => props.previous?.report?.flow.find(p =>
  p.skill === current.value.skill && p.start === current.value.start && p.end === current.value.end))
</script>

<template>
  <section class="flow">
    <h3>连读与节奏</h3>
    <div class="flex wrap">
      <button v-for="(point,i) in points" :key="i" class="tag"
        :class="[point.status, {current:i===selected}]" :aria-pressed="i===selected" @click="selected=i">
        {{skills[point.skill]}} · {{point.phrase}}
      </button>
    </div>
    <div class="point">
      <div class="row wrap">
        <strong :class="current.status">{{skills[current.skill]}} · {{flowLabels[current.status]}}</strong>
        <div class="flex wrap">
          <button class="link" :disabled="locked" @click="emit('speak',current.phrase)"><Volume2/>听词组</button>
          <button v-if="clip" class="link" :disabled="locked" @click="emit('play',clip)"><Play/>整句原声</button>
        </div>
      </div>
      <p>{{current.observation}}</p>
      <p v-if="last" class="muted">上一遍 · {{last.observation}}</p>
      <p>{{current.suggestion}}</p>
      <div lang="en" class="pattern">{{current.practice}}</div>
      <small>跟读提示　‿ 连读　( ) 轻读　大写重读　| 意群分界</small>
    </div>
  </section>
</template>

<style scoped>
.flow{margin:18px 0;border-block:1px solid var(--line);padding:18px 0}
h3{font-size:16px;margin-bottom:12px}
.tag{overflow-wrap:anywhere;max-width:100%;text-align:left}
.natural{color:var(--green)}
.practice{color:#a2442e}
.pattern{font:600 23px/1.4 Georgia,serif;color:#155747;margin:12px 0 4px}
</style>
