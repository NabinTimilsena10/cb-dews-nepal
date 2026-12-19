import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'

/** Any address that is not a page. */
export function NotFoundPage() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-3">
      <title>{`${t('notFound.title')} · ${t('app.name')}`}</title>
      <h1>{t('notFound.title')}</h1>
      <p>{t('notFound.text')}</p>
      <Link to="/" className="self-start font-semibold">
        {t('alerts.back')}
      </Link>
    </div>
  )
}
