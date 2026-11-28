import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, fs: { allow: ['.', '../ml_model/delivery/chart_data.json', '../ml_model/shared/offer_rules.json'] } },
})
