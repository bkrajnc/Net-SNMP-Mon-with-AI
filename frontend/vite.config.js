import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    proxy: {
      '/api': 'http://api-backend:8000',
      '/ws': { target: 'ws://api-backend:8000', ws: true }
    }
  }
})
