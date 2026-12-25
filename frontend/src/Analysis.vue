<script setup lang="ts">
import {computed, ref, watch} from 'vue'
import {Upload} from 'lucide-vue-next'
import Diagnosis, {type DiagnosisResult} from './Diagnosis.vue'

type Minute = {
  minute: string
  requests: number
  error_pct: number
  p95_ms: number
  score: number
  flagged: boolean
  reasons: string[]
}
type Report = {
  id:number
  service_id:number
  summary:string
  windows:Minute[] | null
  diagnosis:DiagnosisResult | null
}
const props = defineProps<{services:{id:number,name:string}[]}>()
const emit = defineEmits(['saved'])
const service = ref<number>()
const file = ref<File>()
const report = ref<Report>()
const busy = ref(false)
const error = ref('')
const metrics = {p95_ms:'P95 latency (ms)', error_pct:'5xx rate (%)', requests:'Requests'}
const metric = ref<keyof typeof metrics>('p95_ms')
const windows = computed(() => report.value?.windows ?? [])
const maximum = computed(() => Math.max(...windows.value.map(w => w[metric.value])))
const selected = ref<Minute>()
const flagged = computed(() => windows.value.filter(w => w.flagged))
const time = (w:Minute) => w.minute.slice(0,16).replace('T',' ')

watch(() => props.services, list => {
  if (!service.value && list.length) service.value = list[0].id
}, {immediate:true})

function choose(event:Event) {
  file.value = (event.target as HTMLInputElement).files?.[0]
  error.value = ''
}

async function load(id?:number) {
  if (busy.value) return
  const form = new FormData()
  if (!id) {
    if (!file.value || !service.value) return
    form.append('service_id',String(service.value))
    form.append('file',file.value)
  }
  busy.value = true
  error.value = ''
  report.value = undefined
  try {
    const response = id
      ? await fetch('/api/v1/incidents/' + id)
      : await fetch('/api/v1/incidents',{method:'POST',body:form})
    const data = await response.json()
    if (!response.ok) {
      error.value = typeof data.detail === 'string' ? data.detail : 'Check your file and service.'
      return
    }
    report.value = data
    selected.value = windows.value.find(w => w.flagged) ?? windows.value[0]
    if (!id) emit('saved')
  } catch {
    error.value = 'Analysis unavailable. Check FastAPI and try again.'
  } finally {
    busy.value = false
  }
}
defineExpose({load})
</script>
<template>
<section class="panel mb-5" id="analysis">
  <div class="flex justify-between flex-wrap gap-2">
    <h2>Analyze request logs</h2>
    <a href="/sample.csv" download class="text-indigo-700 underline">Download sample CSV</a>
  </div>
  <p class="my-2 text-sm text-slate-600">10–1,440 observed minutes · UTF-8 · 2 MiB max. Reports and diagnoses stay local. Raw logs are discarded.</p>
  <details class="text-sm mb-4">
    <summary class="cursor-pointer text-indigo-700">Accepted formats</summary>
    <p>CSV columns: timestamp,status,latency_ms</p>
    <p>LOG or TXT: 2026-12-24T10:00:00Z 200 120 optional message</p>
  </details>
  <form v-if="services.length" @submit.prevent="load()" class="flex flex-wrap items-center gap-3">
    <select aria-label="Service" class="border border-slate-300 rounded-lg p-2 max-w-full" v-model="service" :disabled="busy">
      <option v-for="s in services" :key="s.id" :value="s.id">{{s.name}}</option>
    </select>
    <input aria-label="Request log" type="file" required accept=".csv,.log,.txt" :disabled="busy" @change="choose"
      class="flex-1 min-w-52 max-w-full file:rounded-lg file:bg-indigo-50 file:text-indigo-800 file:p-2 file:mr-2 file:cursor-pointer"/>
    <button class="action" :disabled="busy"><Upload :size="17"/>{{busy?'Loading…':'Analyze'}}</button>
  </form>
  <p v-else>Add a service above to start.</p>
  <p role="alert" class="text-red-700 mt-2">{{error}}</p>
  <div v-if="report" class="mt-5 border-t border-slate-200 pt-5">
    <small>Report #{{report.id}} · {{services.find(s=>s.id===report?.service_id)?.name}}</small>
    <h2>{{report.summary}}</h2>
    <template v-if="selected && windows.length">
      <div class="flex flex-wrap gap-2 my-4">
        <button v-for="(label,key) in metrics" :key="key" :aria-pressed="metric===key"
          class="rounded-lg text-sm px-3 py-2 bg-slate-100 aria-pressed:bg-indigo-700 aria-pressed:text-white"
          @click="metric=key">{{label}}</button>
      </div>
      <small>Peak {{maximum}} · Orange marks flagged minutes. Select a bar for details.</small>
      <div class="overflow-x-auto">
        <div class="flex gap-1 h-40 my-3" :style="{minWidth:windows.length*12+'px'}">
          <button v-for="w in windows" :key="w.minute" @click="selected=w"
            :title="time(w)+' UTC · '+w[metric]" :aria-label="time(w)+' UTC '+w[metric]+(w.flagged?' flagged':'')"
            class="flex-1 flex items-end bg-slate-50" :class="{'outline -outline-offset-1 outline-indigo-900':selected===w}">
            <span class="w-full rounded-t" :class="w.flagged?'bg-orange-500':'bg-indigo-400'"
              :style="{height:Math.max(2,w[metric]/(maximum || 1)*100)+'%'}"></span>
          </button>
        </div>
      </div>
      <div class="rounded-lg bg-slate-50 p-4">
        <b>{{time(selected)}} UTC · {{selected.flagged?'Flagged':'Unflagged'}}</b>
        <p>{{selected.requests}} requests · {{selected.error_pct}}% errors · {{selected.p95_ms}} ms P95 · Score {{selected.score}}</p>
        <p v-for="reason in selected.reasons" :key="reason" class="text-orange-800">{{reason}}</p>
      </div>
      <small>Compared with this file’s median. A flag requires a negative Isolation Forest score and a significant metric change. Missing minutes are omitted.</small>
      <details v-if="flagged.length" class="mt-4 rounded-xl border border-slate-200 p-4">
        <summary class="cursor-pointer font-semibold">Flagged evidence · {{flagged.length}} minutes</summary>
        <div class="max-h-72 overflow-auto">
          <button v-for="w in flagged" :key="w.minute" @click="selected=w"
            class="block text-left w-full p-3 rounded-lg mt-1 hover:bg-indigo-50"
            :class="{'bg-indigo-50':selected===w}">
            <b>{{time(w)}} UTC</b> · {{w.requests}} requests · {{w.error_pct}}% 5xx · {{w.p95_ms}} ms P95
            <small class="block">{{w.reasons.join(' · ')}}</small>
          </button>
        </div>
      </details>
      <Diagnosis v-if="flagged.length" :key="report.id" :id="report.id"
        :saved="report.diagnosis" @changed="emit('saved')"/>
    </template>
    <p v-else>No minute data for this older report.</p>
  </div>
</section>
</template>
