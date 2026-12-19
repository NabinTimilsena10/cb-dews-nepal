/**
 * Nepali / English (decision D7). The chosen language is remembered in the browser
 * (localStorage), and also set on <html lang> so screen readers and fonts use it.
 */
import i18n from 'i18next'
import { initReactI18next, useTranslation } from 'react-i18next'

import { en } from './locales/en'
import { ne } from './locales/ne'

export type Language = 'en' | 'ne'

const STORAGE_KEY = 'cbdews.language'

// Lets TypeScript check every t('...') key against en.ts.
declare module 'i18next' {
  interface CustomTypeOptions {
    defaultNS: 'translation'
    resources: { translation: typeof en }
  }
}

function startLanguage(): Language {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (saved === 'en' || saved === 'ne') return saved
  } catch {
    // storage blocked (private mode): fall through to the browser language
  }
  return navigator.language.toLowerCase().startsWith('ne') ? 'ne' : 'en'
}

i18n.on('languageChanged', (language) => {
  document.documentElement.lang = language
  try {
    localStorage.setItem(STORAGE_KEY, language)
  } catch {
    // not remembered, but the switch still works
  }
})

void i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, ne: { translation: ne } },
  lng: startLanguage(),
  fallbackLng: 'en',
  interpolation: { escapeValue: false }, // React already escapes text
})

/** The current language, and a function to change it. */
export function useLanguage() {
  const { i18n: instance } = useTranslation()
  const language: Language = instance.language === 'ne' ? 'ne' : 'en'
  return { language, setLanguage: (next: Language) => void instance.changeLanguage(next) }
}

/** Pick the field for the current language, e.g. localized(ward, 'name', 'ne') -> ward.name_ne */
export function localized<K extends string>(
  item: Record<`${K}_en` | `${K}_ne`, string>,
  field: K,
  language: Language,
): string {
  return item[`${field}_${language}`] || item[`${field}_en`]
}

export default i18n
