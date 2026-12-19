/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Where the Django API runs, e.g. http://localhost:8000 (see web/.env.example). */
  readonly VITE_API_BASE_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
