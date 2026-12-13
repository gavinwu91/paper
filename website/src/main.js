import { createApp, createSSRApp } from 'vue'
import App from './App.vue'
import './style.css'
import './motion.css'

const container = document.querySelector('#app')
const app = container.hasChildNodes() ? createSSRApp : createApp
app(App, {
  path: location.pathname,
  initialSelection: container.hasChildNodes() ? '' : new URLSearchParams(location.search).get('product') || '',
}).mount(container)
