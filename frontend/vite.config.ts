import { defineConfig, type Plugin } from 'vite'
import vue from '@vitejs/plugin-vue'

const buildId = Date.now().toString(36)

function emitVersionJsonPlugin(id: string): Plugin {
  return {
    name: 'perolgo-version-json',
    generateBundle() {
      this.emitFile({
        type: 'asset',
        fileName: 'version.json',
        source: JSON.stringify({ buildId: id }) + '\n',
      })
    },
  }
}

export default defineConfig({
  plugins: [vue(), emitVersionJsonPlugin(buildId)],
  define: {
    __APP_BUILD_ID__: JSON.stringify(buildId),
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
  test: {
    environment: 'node',
  },
})
