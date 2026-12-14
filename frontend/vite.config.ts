import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwind from '@tailwindcss/vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  const target = env.VITE_BACKEND_URL || 'http://127.0.0.1:8001'
  const proxy = {
    '/api/health': { target, changeOrigin: true, rewrite: () => '/health' },
    '/api': { target, changeOrigin: true },
  }
  return {
    plugins: [react(), tailwind()],
    server: { host: '127.0.0.1', port: 5173, strictPort: true, proxy },
    preview: { host: '127.0.0.1', port: 5173, strictPort: true, proxy },
  }
})
