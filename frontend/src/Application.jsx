import { BrowserRouter } from 'react-router-dom'
import { QueryClientProvider } from '@tanstack/react-query'
import { Toaster } from 'sonner'
import App from './App.jsx'
import ErrorBoundary from './components/errors/ErrorBoundary.jsx'
import OfflineBanner from './components/errors/OfflineBanner.jsx'
import useNetworkStatus from './hooks/useNetworkStatus.js'
import { AuthProvider } from './context/AuthContext.jsx'
import { queryClient } from './services/queryClient.js'
import './components/common/feedback.css'

export default function Application() {
  const online = useNetworkStatus()
  return (
    <ErrorBoundary>
      <OfflineBanner online={online} />
      <div hidden={!online}>
        <QueryClientProvider client={queryClient}>
          <BrowserRouter>
            <AuthProvider>
              <App />
            </AuthProvider>
          </BrowserRouter>
        </QueryClientProvider>
      </div>
      <Toaster className="app-toaster" position="top-right" closeButton duration={4000}
        visibleToasts={3} offset={{ top: 20, right: 20 }} mobileOffset={{ top: 12, left: 12, right: 12 }}
        containerAriaLabel="Notifications" />
    </ErrorBoundary>
  )
}
