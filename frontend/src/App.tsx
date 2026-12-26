import { Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider, useAuth } from './features/auth/AuthContext'
import LoginPage from './pages/LoginPage'
import DeskLayout from './pages/DeskLayout'
import ConversationsPage from './pages/ConversationsPage'
import ConversationDetailPage from './pages/ConversationDetailPage'
import AnalyticsPage from './pages/AnalyticsPage'
import ChatPage from './pages/ChatPage'
import HealthPage from './pages/HealthPage'
import BrandsPage from './pages/BrandsPage'

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { token } = useAuth()
  if (!token) return <Navigate to="/login" replace />
  return <>{children}</>
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/chat/:token" element={<ChatPage />} />
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <DeskLayout />
            </ProtectedRoute>
          }
        >
          <Route index element={<Navigate to="/conversations" replace />} />
          <Route path="conversations" element={<ConversationsPage />} />
          <Route path="conversations/:id" element={<ConversationDetailPage />} />
          <Route path="analytics" element={<AnalyticsPage />} />
          <Route path="brands" element={<BrandsPage />} />
          <Route path="health" element={<HealthPage />} />
        </Route>
      </Routes>
    </AuthProvider>
  )
}
