<script setup lang="ts">
import {computed, onMounted, ref} from 'vue'

type Counts = Record<string,number>
type Case = {
  expected:string|null
  selected:string|null
  retrieved:string[]
  flagged:number[]
  target:number|null
  seconds:number
  cited:boolean
}
type Benchmark = {created_at:string, summary:Counts, rows:Case[]}
const props = defineProps<{stats:{total:number, statuses:Counts, services:Counts}}>()
const charts = [
  {title:'Report status', counts:props.stats.statuses},
  {title:'Reports by service', counts:props.stats.services}
]
const report = ref<Benchmark|null>(null)
const message = ref('Loading benchmark…')
const failuresOnly = ref(false)
function ratio(n:number, total:number) {
  return total ? Math.round(n/total*100)+'% · '+n+'/'+total : 'No data'
}
const metrics = computed(() => {
  if (!report.value) return []
  const {summary:s, rows} = report.value
  const firstMatches = rows.filter(row => row.expected && row.expected===row.retrieved[0])
  return [
    ['Minute detection F1', s.f1.toFixed(3)],
    ['Expected passage in top 3', ratio(s.retrieval_hits,s.incidents)],
    ['First passage baseline', ratio(firstMatches.length,s.incidents)],
    ['TinyLlama cause match', ratio(s.correct,s.incidents)],
    ['Exact citation match', ratio(s.citations,s.predictions)],
    ['Controls with false alarms', ratio(s.false_alarms,s.controls)],
    ['Median time', s.median+'s'],
    ['P95 time', s.p95+'s'],
    ['Incidents without a hypothesis', rows.filter(row => row.expected && !row.selected).length.toString()]
  ]
})
function failed(row:Case) {
  const expectedFlags = row.target===null ? 0 : 1
  return row.flagged.length!==expectedFlags ||
    (row.target!==null && !row.flagged.includes(row.target)) ||
    row.expected!==row.selected || (row.selected && !row.cited)
}
onMounted(async()=>{
  try {
    const response = await fetch('/api/v1/benchmark')
    if(!response.ok) throw new Error()
    report.value = await response.json()
    message.value = 'No run yet. From backend, run python -m app.benchmark with the virtual environment active, then refresh.'
  } catch {
    message.value = 'Benchmark unavailable. Check the local API and refresh.'
  }
})
</script>

<template>
  <h2>Live workspace · {{stats.total}} reports</h2>
  <div class="grid md:grid-cols-2 gap-4 mt-3 mb-8">
    <section v-for="chart in charts" :key="chart.title" class="panel min-w-0">
      <h2>{{chart.title}}</h2>
      <small v-if="!stats.total">Analyze a file to populate this chart.</small>
      <div v-for="(n,key) in chart.counts" :key="key" class="mt-4">
        <div class="flex justify-between gap-3"><span class="break-all">{{key}}</span><b>{{n}}</b></div>
        <div class="h-2 mt-1 rounded-full bg-indigo-50">
          <div class="h-full bg-indigo-500 rounded-full" :style="{width:100*n/stats.total+'%'}"></div>
        </div>
      </div>
    </section>
  </div>
  <section class="panel">
    <div class="flex flex-wrap justify-between gap-2">
      <h2>Synthetic benchmark</h2>
      <a v-if="report" href="/api/v1/benchmark" download="signal-benchmark.json" class="text-indigo-700 underline">Download results</a>
    </div>
    <p v-if="!report" role="status">{{message}}</p>
    <template v-else>
      <small>{{new Date(report.created_at).toLocaleString()}} · {{report.summary.incidents}} incident cases · {{report.summary.controls}} normal controls</small>
      <div class="grid sm:grid-cols-2 lg:grid-cols-3 gap-3 my-5">
        <div v-for="[label,value] in metrics" :key="label" class="p-4 bg-slate-50 rounded-xl">
          <small>{{label}}</small><div class="text-xl font-semibold">{{value}}</div>
        </div>
      </div>
      <p class="text-sm text-slate-600">Five scenarios with four variations each. The baseline picks the first passage above the similarity cutoff. TinyLlama chooses among up to three. Both use all incident cases, counting missed detections and abstentions as misses. An exact quote can still support the wrong hypothesis. Timings include initial model loading.</p>
      <label class="block my-4"><input type="checkbox" v-model="failuresOnly"> Show only errors</label>
      <p v-if="failuresOnly && !report.rows.some(failed)">No errors in this run.</p>
      <details v-for="(row,i) in report.rows" :key="i" v-show="!failuresOnly || failed(row)" class="py-3 border-t border-slate-200">
        <summary class="cursor-pointer">#{{i+1}} · {{row.expected || 'Normal'}} ·
          <b :class="failed(row)?'text-orange-800':'text-emerald-700'">{{failed(row)?'Mismatch':'Match'}}</b>
          · {{row.seconds}}s</summary>
        <div class="text-sm p-3 bg-slate-50 mt-2 rounded-lg">
          <p>Expected minute: {{row.target ?? 'None'}} · Flagged: {{row.flagged.join(', ') || 'None'}}</p>
          <p>Retrieved: {{row.retrieved.join(' · ') || 'None'}}</p>
          <p>Selected: {{row.selected || 'No hypothesis'}} · Citation: {{row.selected ? (row.cited?'Verified':'Unverified') : 'N/A'}}</p>
        </div>
      </details>
    </template>
  </section>
</template>
