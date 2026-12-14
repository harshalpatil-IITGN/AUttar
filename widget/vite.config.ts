import { defineConfig } from 'vite'

export default defineConfig(({ mode }) => {
  const local = mode === 'local-api'
  const port = local ? Number(process.env.AUTTAR_WIDGET_API_PORT || '8000') : 8001
  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    throw new Error('AUTTAR_WIDGET_API_PORT must be an integer from 1 to 65535')
  }
  const proxy = { '/v1': 'http://127.0.0.1:' + port }
  return {
    define: { __AUTTAR_USE_LOCAL_API__: JSON.stringify(local) },
    server: { proxy },
    preview: { proxy },
  }
})
