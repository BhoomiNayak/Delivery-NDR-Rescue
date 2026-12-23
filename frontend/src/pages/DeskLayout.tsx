import { Outlet, NavLink } from 'react-router-dom'
import { useAuth } from '../features/auth/AuthContext'
import { MessageSquare, BarChart2, LogOut } from 'lucide-react'

export default function DeskLayout() {
  const { logout } = useAuth()

  return (
    <div className="flex h-screen bg-gray-50">
      {/* Sidebar */}
      <aside className="w-56 bg-gray-900 text-white flex flex-col">
        <div className="px-5 py-4 border-b border-gray-700">
          <span className="font-bold text-lg tracking-tight">NDR Rescue</span>
          <span className="ml-2 text-xs text-red-400">●</span>
        </div>
        <nav className="flex-1 py-4 space-y-1">
          <NavLink to="/conversations"
            className={({ isActive }) =>
              `flex items-center gap-2 px-5 py-2.5 text-sm rounded-r-full transition ${isActive ? 'bg-red-500 text-white' : 'text-gray-300 hover:bg-gray-800'}`
            }>
            <MessageSquare size={16} /> Conversations
          </NavLink>
          <NavLink to="/analytics"
            className={({ isActive }) =>
              `flex items-center gap-2 px-5 py-2.5 text-sm rounded-r-full transition ${isActive ? 'bg-red-500 text-white' : 'text-gray-300 hover:bg-gray-800'}`
            }>
            <BarChart2 size={16} /> Analytics
          </NavLink>
        </nav>
        <button onClick={logout} className="flex items-center gap-2 px-5 py-4 text-gray-400 hover:text-white text-sm border-t border-gray-700">
          <LogOut size={16} /> Sign out
        </button>
      </aside>

      {/* Main */}
      <main className="flex-1 overflow-y-auto">
        <Outlet />
      </main>
    </div>
  )
}
