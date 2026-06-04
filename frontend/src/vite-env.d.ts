/// <reference types="vite/client" />

declare module '*.css' {
  const css: string
  export default css
}

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL: string
  readonly VITE_AMAP_WEB_KEY: string
  readonly VITE_AMAP_WEB_JS_KEY: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
