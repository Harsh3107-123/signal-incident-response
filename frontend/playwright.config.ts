import {defineConfig} from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  workers: 1,
  use: {baseURL: 'http://127.0.0.1:5190', channel: 'msedge'},
  webServer: {
    command: 'npm run dev -- --port 5190',
    url: 'http://127.0.0.1:5190',
    timeout: 60000
  }
})
