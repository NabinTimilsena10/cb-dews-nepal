import { lazy, Suspense, type ReactNode } from 'react'
import { Route, Routes } from 'react-router'

import { AuthProvider } from '@/auth/AuthProvider'
import { RequireStaff } from '@/auth/RequireStaff'
import { Layout } from '@/components/Layout'
import { LoadingRegion } from '@/components/States'
import { Skeleton } from '@/components/ui/skeleton'
import { AlertFormPage } from '@/dashboard/AlertFormPage'
import { AlertReviewPage } from '@/dashboard/AlertReviewPage'
import { AlertsListPage } from '@/dashboard/AlertsListPage'
import { AuditLogPage } from '@/dashboard/AuditLogPage'
import { OverviewPage } from '@/dashboard/OverviewPage'
import { SmsRecipientsPage } from '@/dashboard/SmsRecipientsPage'
import { AlertDetailPage } from '@/pages/AlertDetailPage'
import { ContactsPage } from '@/pages/ContactsPage'
import { HomePage } from '@/pages/HomePage'
import { LoginPage } from '@/pages/LoginPage'
import { NotFoundPage } from '@/pages/NotFoundPage'
import { SafetyPage } from '@/pages/SafetyPage'

// Large libraries are downloaded only when their page is opened: Leaflet (maps) and uPlot (chart).
const MapPage = lazy(() => import('@/pages/MapPage'))
const RainfallPage = lazy(() => import('@/dashboard/RainfallPage'))
const CentresPage = lazy(() => import('@/dashboard/CentresPage'))
const ReportsListPage = lazy(() => import('@/dashboard/ReportsListPage'))
const ReportDetailPage = lazy(() => import('@/dashboard/ReportDetailPage'))

function Lazy({ children, height = 'h-[60vh]' }: { children: ReactNode; height?: string }) {
  return (
    <Suspense
      fallback={
        <LoadingRegion>
          <Skeleton className={height} />
        </LoadingRegion>
      }
    >
      {children}
    </Suspense>
  )
}

/**
 * One web app, three areas (decision D3): public pages (no login), /login, and the
 * authority dashboard under /dashboard (COORDINATOR read-only, AUTHORITY and ADMIN).
 * The citizen account area comes later.
 */
export function App() {
  return (
    <Routes>
      {/* Login state is needed only by the login page and the dashboard. */}
      <Route element={<AuthProvider />}>
        <Route path="dashboard" element={<RequireStaff />}>
          <Route index element={<OverviewPage />} />
          <Route path="alerts" element={<AlertsListPage />} />
          <Route path="alerts/new" element={<AlertFormPage />} />
          <Route path="alerts/:id" element={<AlertReviewPage />} />
          <Route path="alerts/:id/edit" element={<AlertFormPage />} />
          <Route path="reports" element={<Lazy height="h-96"><ReportsListPage /></Lazy>} />
          <Route path="reports/:id" element={<Lazy height="h-96"><ReportDetailPage /></Lazy>} />
          <Route path="rainfall" element={<Lazy height="h-96"><RainfallPage /></Lazy>} />
          <Route path="centres" element={<Lazy height="h-96"><CentresPage /></Lazy>} />
          <Route path="sms-recipients" element={<SmsRecipientsPage />} />
          <Route path="audit" element={<AuditLogPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
        <Route element={<Layout />}>
          <Route path="login" element={<LoginPage />} />
        </Route>
      </Route>

      <Route element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route path="map" element={<Lazy><MapPage /></Lazy>} />
        <Route path="alerts/:id" element={<AlertDetailPage />} />
        <Route path="safety" element={<SafetyPage />} />
        <Route path="contacts" element={<ContactsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
