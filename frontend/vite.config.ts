import config from '../widget/vite.config.ts'

export default (env: Parameters<typeof config>[0]) => config({
  ...env, mode: env.mode === 'mock' ? 'mock' : 'local-api',
})
