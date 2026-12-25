<script setup lang="ts">
import {ref,onMounted,computed} from 'vue'
import {useRoute} from 'vue-router'
import Analysis from './Analysis.vue'
import Evaluation from './Evaluation.vue'

const analysis = ref<InstanceType<typeof Analysis>>()
function openReport(id:number) {
  analysis.value?.load(id)
  document.getElementById('analysis')?.scrollIntoView()
}
import {Activity, LayoutDashboard, Server, History, Plus, RefreshCw, Database, Inbox, X, ChartColumn} from 'lucide-vue-next'

type Service={id:number,name:string,created_at:string}
type Incident={id:number,service_id:number,status:string,summary:string,created_at:string}
const links=[
  {path:'/',name:'Overview',icon:LayoutDashboard},
  {path:'/services',name:'Services',icon:Server},
  {path:'/incidents',name:'Incidents',icon:History},
  {path:'/evaluation',name:'Evaluation',icon:ChartColumn}
]
const stats = ref<{total:number,statuses:Record<string,number>,services:Record<string,number>}>({total:0,statuses:{},services:{}})
const serviceFilter = ref('')
const statusFilter = ref('')
const page = ref(0)
const hasNext = ref(false)
const revision = ref(0)
const route=useRoute()
const services=ref<Service[]>([]), incidents=ref<Incident[]>([])
const modal=ref<HTMLDialogElement>(), name=ref(''), error=ref(''), version=ref(''), busy=ref(false), saving=ref(false)
const date=(s:string)=>new Date(s).toLocaleString()
const heading=computed(()=>links.find(x=>x.path===route.path)?.name)
async function request(path:string,init?:RequestInit){
  const r=await fetch('/api/v1/'+path,init)
  if(!r.ok) throw new Error(r.status===409?'That service already exists.':'Check the API and database connection.')
  return r.json()
}
async function refresh(nextPage=0){
  busy.value=true
  try{
    // Request one extra row so we know when to offer the next page.
    const params = new URLSearchParams({limit:'11', offset:String(nextPage*10)})
    if(serviceFilter.value) params.set('service_id',serviceFilter.value)
    if(statusFilter.value) params.set('status',statusFilter.value)
    const [health,list,recent,counts]=await Promise.all(['health','services','incidents?'+params,'analytics'].map(p=>request(p)))
    services.value=list
    incidents.value=recent.slice(0,10)
    hasNext.value=recent.length>10
    page.value=nextPage
    stats.value=counts
    revision.value++
    version.value=health.pgvector
  } catch {version.value=''}
  finally{busy.value=false}
}
async function add(){
  if(saving.value)return
  saving.value=true
  try {
    await request('services',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:name.value})})
    modal.value?.close()
    await refresh()
  } catch(e){error.value=(e as Error).message}
  finally{saving.value=false}
}
onMounted(refresh)
</script>
<template>
<header class="bg-white border-b border-slate-200">
 <div class="max-w-6xl mx-auto px-5 py-4 flex gap-4 sm:gap-10 items-center flex-wrap">
   <div class="flex gap-2 font-bold text-2xl tracking-tight items-center"><Activity class="bg-indigo-600 text-white p-1.5 rounded-xl" :size="37"/> Signal</div>
   <nav class="flex max-sm:order-last max-sm:w-full max-sm:overflow-auto text-sm text-slate-600">
    <RouterLink v-for="l in links" :key="l.path" :to="l.path"><component :is="l.icon" :size="16"/>{{l.name}}</RouterLink>
   </nav>
   <small class="ml-auto">Local workspace</small>
 </div>
</header>
<main class="max-w-6xl mx-auto px-5 py-10">
 <div class="flex items-center gap-3 flex-wrap mb-7">
  <div class="mr-auto"><div class="text-xs uppercase tracking-widest font-bold text-indigo-600">Incident response</div><h1 class="text-3xl font-bold tracking-tight mt-1">{{heading}}</h1></div>
  <button aria-label="Refresh" class="panel !p-3 !rounded-lg" :disabled="busy" @click="refresh()"><RefreshCw :size="18" :class="{'animate-spin':busy}"/></button>
  <button class="action" :disabled="!version || busy" @click="name='';error='';modal?.showModal()"><Plus :size="18"/>Add service</button>
 </div>
 <div v-if="!version" role="status" class="panel">{{busy?'Connecting…':'Workspace unavailable. Check FastAPI and PostgreSQL, then refresh.'}}</div>
 <Evaluation v-else-if="route.path==='/evaluation'" :key="revision" :stats="stats"/>
 <template v-else>
 <div v-if="route.path==='/'" class="grid sm:grid-cols-3 gap-4 mb-5">
  <section class="panel" v-for="item in [{label:'Registered services',icon:Server,value:services.length},{label:'All reports',icon:Activity,value:stats.total},{label:'PostgreSQL · pgvector '+version,icon:Database,value:'Connected'}]" :key="item.label">
   <small class="flex gap-2 items-center"><component :is="item.icon" :size="17"/>{{item.label}}</small>
   <div class="font-semibold text-2xl mt-3" :class="{'text-emerald-700':item.icon===Database}">{{item.value}}</div>
  </section>
 </div>
 <Analysis v-if="route.path!='/services'" ref="analysis" :services="services" @saved="refresh"/>
 <div class="grid gap-5" :class="{'lg:grid-cols-[1.6fr_1fr]':route.path==='/'}">
  <section v-if="route.path!='/services'" class="panel">
   <h2>Incident history</h2>
   <div class="flex flex-wrap gap-2 my-4">
     <select aria-label="Filter service" v-model="serviceFilter" :disabled="busy" @change="refresh()" class="border rounded-lg p-2 max-w-full">
       <option value="">All services</option>
       <option v-for="s in services" :value="String(s.id)" :key="s.id">{{s.name}}</option>
     </select>
     <select aria-label="Filter status" v-model="statusFilter" :disabled="busy" @change="refresh()" class="border rounded-lg p-2">
       <option value="">All statuses</option>
       <option v-for="s in ['Normal','Review','Needs investigation','Awaiting approval','Simulated','Rejected']" :key="s">{{s}}</option>
     </select>
   </div>
   <div v-if="!incidents.length" class="text-center py-14"><Inbox class="mx-auto text-indigo-500 bg-indigo-50 rounded-full p-3 mb-3" :size="54"/><b>No matching reports</b></div>
   <button v-for="i in incidents" :key="i.id" class="block w-full text-left py-4 border-t border-slate-100 break-words hover:bg-slate-50" @click="openReport(i.id)">
     <small>#{{i.id}} · {{services.find(s=>s.id===i.service_id)?.name}} · {{date(i.created_at)}}</small>
     <span class="block">{{i.summary}}</span>
     <b class="text-indigo-700">{{i.status}} · Open report →</b>
   </button>
   <div v-if="page || hasNext" class="flex justify-between mt-4">
     <button :disabled="busy || !page" @click="refresh(page-1)">Previous</button>
     <small>Page {{page+1}}</small>
     <button :disabled="busy || !hasNext" @click="refresh(page+1)">Next</button>
   </div>
  </section>
  <section v-if="route.path!='/incidents'" class="panel"><h2>Service registry</h2>
   <p v-if="!services.length" class="mt-5 text-slate-600">Add your first service to organize future incident reports.</p>
   <div v-for="s in services" :key="s.id" class="flex items-center gap-3 border-b border-slate-100 py-4"><Server class="text-indigo-500 shrink-0" :size="19"/><div class="break-all"><b>{{s.name}}</b><br><small>Added {{date(s.created_at)}}</small></div></div>
  </section>
 </div>
 </template>
</main>
<dialog ref="modal" aria-label="Add service">
 <form @submit.prevent="add">
  <button type="button" class="float-right" aria-label="Close" @click="modal?.close()"><X/></button>
  <h2>Add service</h2>
  <label class="block mt-5">Service name<input autofocus v-model="name" required maxlength="64" pattern="[a-z0-9][a-z0-9_\-]{0,63}" placeholder="payments-api" class="w-full border rounded-lg p-3 mt-2"/></label>
  <small>Start with a lowercase letter or digit. Hyphens and underscores are allowed.</small>
  <p role="alert" class="text-red-700">{{error}}</p>
  <button class="action w-full mt-5" :disabled="saving">Save service</button>
 </form>
</dialog>
</template>
