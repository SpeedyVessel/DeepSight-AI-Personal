import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    watch: {
      usePolling: true,  // ← Essential for Docker file watching
    },
    host: '0.0.0.0',     // ← Listen on all network interfaces 
    port: 5173,
    strictPort: true,
  },
})
