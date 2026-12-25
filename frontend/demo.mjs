// Replay synthetic responses in the real UI. No service or incident is created.
import {chromium} from '@playwright/test'
import {readFileSync, mkdirSync} from 'node:fs'

const fixture = name => JSON.parse(readFileSync('../backend/storage/'+name+'.json','utf8'))
const {report,diagnosis,decision} = fixture('demo')
const benchmark = fixture('benchmark')
const service = {id:1,name:'payments-api',created_at:report.created_at}
const size = {width:1280,height:800}
mkdirSync('../docs',{recursive:true})
const browser = await chromium.launch({channel:'msedge'})
const context = await browser.newContext({viewport:size,recordVideo:{dir:'test-results',size}})
const page = await context.newPage()
let status = ''
await page.route('**/api/v1/**',async route=>{
  const request = route.request()
  const key = new URL(request.url()).pathname.slice('/api/v1/'.length)
  if(key==='incidents' && request.method()==='POST') status='Review'
  if(key.endsWith('/diagnosis')) status='Awaiting approval'
  if(key.endsWith('/decision')) status='Simulated'
  const responses = {
    health:{pgvector:'1.0'},services:[service],benchmark,
    analytics:status ? {total:1,statuses:{[status]:1},services:{'payments-api':1}} : {total:0,statuses:{},services:{}},
    incidents:request.method()==='POST' ? report : status ? [{...report,status}] : [],
    ['incidents/'+report.id+'/diagnosis']:diagnosis,
    ['incidents/'+report.id+'/decision']:decision
  }
  await route.fulfill({json:responses[key]})
})
const pause = ms => page.waitForTimeout(ms)
const button = name => page.getByRole('button',{name,exact:true})
async function show(locator) {
  await locator.evaluate(el=>el.scrollIntoView({block:'center',behavior:'smooth'}))
  await pause(900)
}
async function click(name) {
  const target = button(name)
  await target.focus()
  await pause(650)
  await target.click()
}
try {
  await page.goto('http://127.0.0.1:18080/')
  await page.evaluate(()=>{
    const badge=document.createElement('div')
    badge.textContent='SIGNAL   /   SYNTHETIC DEMO REPLAY'
    badge.style.cssText='position:fixed;bottom:14px;right:18px;background:#18263d;color:white;border-radius:8px;padding:10px 16px;font:600 12px Segoe UI;letter-spacing:1px;z-index:100'
    document.body.append(badge)
  })
  await page.locator('input[type=file]').setInputFiles('public/sample.csv')
  await pause(1500)
  await click('Analyze')
  await show(page.getByText(/Orange marks/))
  await pause(1900)
  await click('5xx rate (%)')
  await pause(1500)
  await page.getByText(/Flagged evidence/).click()
  await show(page.getByText(/Flagged evidence/))
  await pause(1800)
  await click('Investigate with AI')
  await show(page.getByText(/TinyLlama selected/))
  await pause(3800)
  await show(button('Approve simulation'))
  await pause(1400)
  await click('Approve simulation')
  await pause(1500)
  await click('Run simulation')
  await show(page.getByText(decision.review.outcome))
  await pause(2200)
  await page.evaluate(()=>window.scrollTo({top:0,behavior:'smooth'}))
  await pause(900)
  await page.getByRole('link',{name:'Evaluation'}).click()
  await pause(2100)
  await show(page.getByText('Exact citation match'))
  await pause(3200)
  await page.getByText('Mismatch').first().click()
  await show(page.getByText('Mismatch').first())
  await pause(3000)
} finally {
  await context.close()
  await page.video().saveAs('../docs/signal-demo.webm')
  await browser.close()
}
