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
  review?: {
    id:string
    action:string
    status:string
    comment?:string
    outcome?:string
    decided_at?:string
  }
}

</script>

<script setup lang="ts">
import {computed, ref} from 'vue'

const props = defineProps<{id:number, saved?:DiagnosisResult | null}>()
const result = ref(props.saved)
const review = computed(() => result.value?.review)
const emit = defineEmits(['changed'])
const comment = ref('')
const confirmation = ref<HTMLDialogElement>()
const checked = ref(false)
const busy = ref(false)
const error = ref('')

async function submit(approved?:boolean) {
  if (busy.value) return
  const deciding = approved !== undefined
  const endpoint = deciding ? '/decision' : '/diagnosis'
  const body = deciding ? JSON.stringify({
    proposal_id: review.value?.id, approved, comment:comment.value.trim()
  }) : undefined
  confirmation.value?.close()
  busy.value = true
  error.value = ''
  try {
    const response = await fetch('/api/v1/incidents/' + props.id + endpoint, {
      method:'POST', headers:{'Content-Type':'application/json'}, body
    })
    const data = await response.json()
    if (!response.ok) {
      error.value = typeof data.detail === 'string' ? data.detail : 'Check your input and retry.'
      return
    }
    result.value = data
    checked.value = true
    emit('changed')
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
    <button v-else class="action" :disabled="busy" @click="submit()">
      {{busy ? 'Checking local runbooks…' : 'Investigate with AI'}}
    </button>
    <section v-if="review" class="mt-5 rounded-xl border border-slate-200 p-4">
      <div class="flex items-center gap-3 flex-wrap justify-between">
        <b>Simulation · {{review.action}}</b>
        <span class="rounded-full bg-indigo-50 text-indigo-800 px-3 py-1 text-sm">{{review.status}}</span>
      </div>
      <p class="text-sm mt-2">This exercise uses fictional results. No live service will change.</p>
      <template v-if="review.status==='Awaiting approval'">
        <label class="block mt-4">Review note (required to reject)
          <textarea v-model="comment" maxlength="500" :disabled="busy"
            class="block w-full border rounded-lg p-3 my-2" placeholder="Explain your decision without sharing secrets."></textarea>
        </label>
        <div class="flex gap-3 flex-wrap">
          <button class="action" :disabled="busy" @click="confirmation?.showModal()">Approve simulation</button>
          <button class="rounded-lg border px-4 py-2 disabled:opacity-50" :disabled="busy || !comment.trim()" @click="submit(false)">Reject proposal</button>
        </div>
        <dialog ref="confirmation" aria-label="Confirm simulation">
          <h2>Run this simulation?</h2>
          <p class="my-4">Report #{{id}} · {{review.action}}. Your decision will be final.</p>
          <button class="action" @click="submit(true)">Run simulation</button>
          <button class="px-3" @click="confirmation?.close()">Cancel</button>
        </dialog>
      </template>
      <template v-else>
        <p class="mt-3 font-medium">{{review.outcome || 'Proposal rejected. No simulation ran.'}}</p>
        <p v-if="review.comment" class="break-words">Review note · {{review.comment}}</p>
        <small v-if="review.decided_at">{{new Date(review.decided_at).toLocaleString()}}</small>
      </template>
    </section>
    <div v-else-if="result?.status==='hypothesis'" class="mt-4">
      <p v-if="checked">Needs human investigation. No verified simulation is available.</p>
      <button v-else class="action" :disabled="busy" @click="submit()">Check for a simulation</button>
    </div>
    <p role="alert" class="text-red-700 mt-2">{{error}}</p>
  </section>
</template>
