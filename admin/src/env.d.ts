declare module '*.css' {}

// Vite replaces import.meta.env.BASE_URL: '/' in development, '/admin/' in the production build.
interface ImportMetaEnv { readonly BASE_URL: string }
interface ImportMeta { readonly env: ImportMetaEnv }
