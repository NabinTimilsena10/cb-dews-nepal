import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router'

import { Layout } from '@/components/Layout'
import { LoadingRegion } from '@/components/States'
import { Skeleton } from '@/components/ui/skeleton'
import { AlertDetailPage } from '@/pages/AlertDetailPage'
import { HomePage } from '@/pages/HomePage'
import { NotFoundPage } from '@/pages/NotFoundPage'

// The map library (Leaflet) is large, so it is downloaded only when the map page is opened.
const MapPage = lazy(() => import('@/pages/MapPage'))

/** The public pages (decision D3: citizen and authority areas come later). */
export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route
          path="map"
          element={
            <Suspense
              fallback={
                <LoadingRegion>
                  <Skeleton className="h-[60vh]" />
                </LoadingRegion>
              }
            >
              <MapPage />
            </Suspense>
          }
        />
        <Route path="alerts/:id" element={<AlertDetailPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
