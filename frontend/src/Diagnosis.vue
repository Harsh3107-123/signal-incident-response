<script lang="ts">
type Source = {source:string, excerpt:string, similarity:number}
export type DiagnosisResult = {
  status:string
  message?:string
  observation?:string
  title?:string
  hypothesis?:string
  check?:string
  citation?:number
  sources?:Source[]
}

</script>

<script setup lang="ts">
import {ref} from 'vue'

const props = defineProps<{id:number, saved?:DiagnosisResult | null}>()
const result = ref(props.saved)
const busy = ref(false)
const error = ref('')

async function investigate() {
  busy.value = true
  error.value = ''
  try {
    const response = await fetch('/api/v1/incidents/' + props.id + '/diagnosis', {method:'POST'})
    const data = await response.json()
    if (!response.ok) {
      error.value = data.detail || 'Could not retrieve the diagnosis.'
      return
    }
    result.value = data
  } catch {
    error.value = 'Diagnosis unavailable. Check the API and retry.'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="border-t border-slate-200 mt-5 pt-5" aria-live="polite">
    <h2>Possible cause</h2>
    <p v-if="!result" class="my-2 text-slate-600">Compare the most affected minute with local runbooks. The first request may take a minute.</p>
    <p v-if="result?.observation" class="my-3 text-sm">{{result.observation}}</p>
    <p v-if="result?.message" class="mb-3">{{result.message}}</p>
    <template v-if="result?.status==='hypothesis'">
      <div class="rounded-xl bg-indigo-50 p-4 mb-4">
        <b>{{result.title}} [{{result.citation}}]</b>
        <p class="my-2">{{result.hypothesis}}</p>
        <p><b>Verify next</b> · {{result.check}}</p>
      </div>
      <small>TinyLlama selected a runbook hypothesis. Metrics alone cannot confirm the cause. Similarity measures text match, not confidence.</small>
      <details v-for="(item,index) in result.sources" :key="index" class="mt-3 border rounded-lg border-slate-200 p-3" :open="index+1===result.citation">
        <summary class="cursor-pointer font-medium">[{{index+1}}] {{item.source}} · {{item.similarity.toFixed(2)}} similarity</summary>
        <p class="mt-2 whitespace-pre-line text-sm">{{item.excerpt}}</p>
      </details>
    </template>
    <button v-else class="action" :disabled="busy" @click="investigate">
      {{busy ? 'Checking local runbooks…' : 'Investigate with AI'}}
    </button>
    <p role="alert" class="text-red-700 mt-2">{{error}}</p>
  </section>
</template>
