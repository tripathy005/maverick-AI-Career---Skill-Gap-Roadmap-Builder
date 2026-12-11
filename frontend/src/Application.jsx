import { BrowserRouter } from 'react-router-dom'
import { QueryClientProvider } from '@tanstack/react-query'
import App from './App.jsx'
import ErrorBoundary from './components/errors/ErrorBoundary.jsx'
import OfflineBanner from './components/errors/OfflineBanner.jsx'
import useNetworkStatus from './hooks/useNetworkStatus.js'
import { AuthProvider } from './context/AuthContext.jsx'
import { queryClient } from './services/queryClient.js'

export default function Application() {
  const online = useNetworkStatus()
  return (
    <ErrorBoundary>
      <OfflineBanner online={online} />
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <AuthProvider>
            <App />
          </AuthProvider>
        </BrowserRouter>
      </QueryClientProvider>
    </ErrorBoundary>
  )
}
