import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Vite configuration targeting dev proxying to our backend container
export default defineConfig({
  plugins: [
    react()
  ],
  server: {
    host: true,
    allowedHosts: true,
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        secure: false,
        ws: true,
      }
    }
  }
})
