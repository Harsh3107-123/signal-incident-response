import {createApp, h} from 'vue'
import {createRouter, createWebHistory, RouterView} from 'vue-router'
import Dashboard from './Dashboard.vue'
import './style.css'

const router = createRouter({
  history: createWebHistory(),
  routes: ['/', '/services', '/incidents', '/evaluation'].map(path => ({path, component: Dashboard}))
})
createApp({render: () => h(RouterView)}).use(router).mount('#app')
