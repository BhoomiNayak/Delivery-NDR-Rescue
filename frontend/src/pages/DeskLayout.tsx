import { Outlet, NavLink } from 'react-router-dom'
import { useAuth } from '../features/auth/AuthContext'
import { MessageSquare, BarChart2, LogOut, PackageCheck, Activity, Settings } from 'lucide-react'

export default function DeskLayout() {
  const { logout } = useAuth()

  const navCls = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-3 px-4 py-2.5 text-sm rounded-lg mx-2 transition-colors ${
      isActive
        ? 'bg-white/10 text-white font-semibold'
        : 'text-gray-400 hover:text-white hover:bg-gray-800'
    }`

  return (
    <div className="desk flex h-dvh bg-gray-50 overflow-hidden">
      {/* Sidebar */}
      <aside className="rail w-56 bg-gray-900 flex flex-col shrink-0">
        <div className="px-5 py-4 border-b border-gray-800">
          <div className="flex items-center gap-2">
            <PackageCheck size={34} className="bg-red-600 rounded-xl text-white p-1.5" />
            <span className="font-bold text-white text-lg tracking-tight">NDR Rescue</span>
          </div>
          <p className="text-xs text-gray-500 mt-0.5">Delivery operations desk</p>
        </div>

        <nav className="flex-1 py-5 space-y-1"><p>Workspace</p>
          <NavLink to="/conversations" className={navCls}>
            <MessageSquare size={18} />
            <span>Conversations</span>
          </NavLink>
          <NavLink to="/analytics" className={navCls}>
            <BarChart2 size={18} />
            <span>Analytics</span>
          </NavLink>
          <p>Administration</p>
          <NavLink to="/health" className={navCls}>
            <Activity size={18} />
            <span>System Health</span>
          </NavLink>
          <NavLink to="/brands" className={navCls}>
            <Settings size={18} />
            <span>Brand Settings</span>
          </NavLink>
        </nav>

        <div className="p-3 border-t border-gray-800">
          <button
            onClick={logout}
            className="flex items-center gap-3 w-full px-4 py-2.5 text-sm text-gray-400 hover:text-white hover:bg-gray-800 rounded-lg transition-colors"
          >
            <LogOut size={18} />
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
