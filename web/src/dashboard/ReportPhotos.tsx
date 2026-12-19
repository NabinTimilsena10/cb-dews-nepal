import { ImageOff, ShieldCheck, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'

import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'

import { usePhoto } from './queries'
import type { ReportPhoto } from './types'

/**
 * The report's photos as thumbnails; a click shows the full photo in a dialog.
 * The photos are private, so each one is downloaded with the login token (usePhoto).
 */
export function ReportPhotos({ reportId, photos }: { reportId: number; photos: ReportPhoto[] }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState<number | null>(null)

  if (photos.length === 0) return <p className="text-muted-foreground">{t('dashboard.reportDetail.noPhotos')}</p>
  return (
    <div className="flex flex-col gap-3">
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3" data-testid="report-photos">
        {photos.map((photo, i) => (
          <li key={photo.id}>
            <button
              type="button"
              onClick={() => setOpen(i)}
              className="block w-full overflow-hidden rounded-md border border-border bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
              aria-label={t('dashboard.reportDetail.enlarge', { n: i + 1 })}
            >
              <PrivateImage
                path={photo.thumbnail_url}
                alt={t('dashboard.reportDetail.photoAlt', { n: i + 1, id: reportId })}
                className="aspect-[4/3] w-full object-cover"
              />
            </button>
          </li>
        ))}
      </ul>
      <p className="flex items-start gap-2 text-sm text-muted-foreground">
        <ShieldCheck aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
        {t('dashboard.reportDetail.photoPrivacy')}
      </p>
      {open !== null && (
        <PhotoDialog
          photo={photos[open]}
          alt={t('dashboard.reportDetail.photoAlt', { n: open + 1, id: reportId })}
          onClose={() => setOpen(null)}
        />
      )}
    </div>
  )
}

function PrivateImage({ path, alt, className }: { path: string; alt: string; className?: string }) {
  const { t } = useTranslation()
  const photo = usePhoto(path)
  if (photo.isPending) return <Skeleton className={className} />
  if (photo.isError)
    return (
      <span role="img" aria-label={t('dashboard.reportDetail.photoError')} className={`grid place-items-center text-muted-foreground ${className ?? ''}`}>
        <ImageOff aria-hidden="true" className="size-8" />
      </span>
    )
  return <img src={photo.data} alt={alt} className={className} />
}

/** The full photo in the browser's own modal <dialog> (focus trap, Escape closes it). */
function PhotoDialog({ photo, alt, onClose }: { photo: ReportPhoto; alt: string; onClose: () => void }) {
  const { t } = useTranslation()
  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal()
    return () => dialog?.close()
  }, [])

  return (
    <dialog
      ref={ref}
      aria-label={alt}
      data-testid="photo-dialog"
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      onClick={(event) => event.target === ref.current && onClose()} // a click on the dark backdrop
      className="m-auto max-h-[95dvh] w-[min(64rem,calc(100vw-1rem))] rounded-lg bg-card p-0 shadow-xl backdrop:bg-slate-900/80"
    >
      <div className="flex items-center justify-between gap-2 border-b border-border p-2 pl-4">
        <p className="font-semibold">{alt}</p>
        <Button variant="outline" onClick={onClose} autoFocus>
          <X aria-hidden="true" />
          {t('dashboard.reportDetail.close')}
        </Button>
      </div>
      <PrivateImage path={photo.url} alt={alt} className="max-h-[80dvh] w-full bg-black object-contain" />
    </dialog>
  )
}
