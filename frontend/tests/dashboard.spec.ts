import {test, expect} from '@playwright/test'

// Keep browser tests independent of the user's local incident history.
test.beforeEach(async ({page}) => {
  const service = {id:1, name:'demo-api', created_at:'2026-01-01T10:00:00Z'}
  const report = {id:7, service_id:1, summary:'Test spike', status:'Review', created_at:service.created_at}
  const window = {minute:service.created_at, p95_ms:800, requests:20, error_pct:10,
    score:-0.1, flagged:true, reasons:['Latency spike']}
  await page.route('**/api/v1/**', async route => {
    const url = new URL(route.request().url())
    const responses:Record<string,unknown> = {
      health:{pgvector:'1'}, services:[service],
      analytics:{total:1, statuses:{Review:1}, services:{'demo-api':1}},
      incidents:url.searchParams.get('status')==='Normal' ? [] : [report],
      'incidents/7':{...report,windows:[window],diagnosis:null},
      benchmark:{created_at:service.created_at,summary:{incidents:1,controls:0,f1:1,
        retrieval_hits:1,correct:0,predictions:1,citations:1,median:2,p95:2,false_alarms:0},
        rows:[{expected:'Slow queries',selected:'Queue saturation',retrieved:['Slow queries'],
          target:10,flagged:[10],cited:true,seconds:2}]}
    }
    await route.fulfill({json:responses[url.pathname.replace('/api/v1/','')]})
  })
})

test('filter and reopen minute evidence', async ({page}) => {
  await page.goto('/incidents')
  await page.getByLabel('Filter status').selectOption('Normal')
  await expect(page.getByText('No matching reports')).toBeVisible()
  await page.getByLabel('Filter status').selectOption('Review')
  await page.getByText('Test spike').click()
  await page.getByText(/Flagged evidence/).click()
  await expect(page.getByRole('button',{name:/Latency spike/})).toBeVisible()
})

test('inspect a mismatch on mobile', async ({page}) => {
  await page.setViewportSize({width:390,height:844})
  await page.goto('/')
  await page.getByRole('link',{name:'Evaluation'}).click()
  await expect(page.getByText('Live workspace · 1 reports')).toBeVisible()
  await page.getByLabel('Show only errors').check()
  await page.getByText('Mismatch').click()
  await expect(page.getByText(/Selected: Queue saturation/)).toBeVisible()
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
})
