import { Outlet, NavLink, Link } from 'react-router-dom'
import { useAuth } from '../features/auth/AuthContext'
import { MessageSquare, BarChart2, LogOut, Zap, Activity, Settings } from 'lucide-react'

export default function DeskLayout() {
  const { logout } = useAuth()

  const navCls = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-3 px-4 py-2.5 text-sm rounded-lg mx-2 transition-colors ${
      isActive
        ? 'bg-red-500 text-white'
        : 'text-gray-400 hover:text-white hover:bg-gray-800'
    }`

  return (
    <div className="flex h-screen bg-gray-50 overflow-hidden">
      {/* Sidebar */}
      <aside className="w-56 bg-gray-900 flex flex-col shrink-0">
        <div className="px-5 py-4 border-b border-gray-800">
          <div className="flex items-center gap-2">
            <Zap size={18} className="text-red-400" />
            <span className="font-bold text-white text-sm tracking-tight">NDR Rescue</span>
          </div>
          <p className="text-xs text-gray-500 mt-0.5">Delivery operations desk</p>
        </div>

        <nav className="flex-1 py-3 space-y-0.5">
          <NavLink to="/conversations" className={navCls}>
            <MessageSquare size={15} />
            <span>Conversations</span>
          </NavLink>
          <NavLink to="/analytics" className={navCls}>
            <BarChart2 size={15} />
            <span>Analytics</span>
          </NavLink>
          <NavLink to="/health" className={navCls}>
            <Activity size={15} />
            <span>System Health</span>
          </NavLink>
          <NavLink to="/brands" className={navCls}>
            <Settings size={15} />
            <span>Brand Settings</span>
          </NavLink>
        </nav>

        <div className="p-3 border-t border-gray-800">
          <button
            onClick={logout}
            className="flex items-center gap-3 w-full px-4 py-2.5 text-sm text-gray-400 hover:text-white hover:bg-gray-800 rounded-lg transition-colors"
          >
            <LogOut size={15} />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      {/* Content */}
      <main className="flex-1 overflow-y-auto min-w-0">
        <Outlet />
      </main>
    </div>
  )
}
