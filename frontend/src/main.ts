import { createApp } from 'vue'
import './style.css'
import App from './App.vue'
import { initVisualViewportSync } from './utils/visualViewport'

initVisualViewportSync()

createApp(App).mount('#app')

if ('serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => {
      // Ignore registration failures on unsupported environments
    })
  })
}
