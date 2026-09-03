import React from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { Logo } from './Logo';
import { PlusCircle, Video, Sun, ChevronDown, LogOut } from 'lucide-react';
import { useAuth } from '../../auth/authContext';

interface HeaderProps {
  darkMode?: boolean;
  onToggleDarkMode?: () => void;
}

export const Header: React.FC<HeaderProps> = ({ darkMode = false, onToggleDarkMode }) => {
  const location = useLocation();
  const { user, logout } = useAuth();
  const initial = user?.display_name.trim().charAt(0).toUpperCase() || 'U';

  return (
    <header className="sticky top-0 z-40 w-full bg-white/90 dark:bg-slate-900/90 backdrop-blur-md border-b border-slate-100 dark:border-slate-800 transition-colors">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-18 flex items-center justify-between gap-4">
        {/* Left: Logo */}
        <Logo />

        {/* Middle: Navigation Links */}
        <nav className="flex items-center gap-2">
          <NavLink
            to="/create"
            className={({ isActive }) =>
              `flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold transition-all duration-150 ${
                isActive || location.pathname === '/'
                  ? 'bg-indigo-50/90 text-indigo-600 dark:bg-indigo-950/60 dark:text-indigo-400 font-bold'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50 dark:text-slate-300 dark:hover:text-white dark:hover:bg-slate-800/60'
              }`
            }
          >
            <PlusCircle className="w-4 h-4" />
            <span>Tạo video</span>
          </NavLink>

          <NavLink
            to="/videos"
            className={({ isActive }) =>
              `flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold transition-all duration-150 ${
                isActive
                  ? 'bg-indigo-50/90 text-indigo-600 dark:bg-indigo-950/60 dark:text-indigo-400 font-bold border border-indigo-100/60 dark:border-indigo-900/50'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50 dark:text-slate-300 dark:hover:text-white dark:hover:bg-slate-800/60'
              }`
            }
          >
            <Video className="w-4 h-4" />
            <span>Lịch sử video</span>
          </NavLink>
        </nav>

        {/* Right: Actions & Profile */}
        <div className="flex items-center gap-3">
          {/* Theme Toggle Button */}
          <button
            onClick={onToggleDarkMode}
            type="button"
            className="p-2 text-slate-400 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200 rounded-xl hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors focus:outline-none"
            title="Đổi giao diện"
          >
            {darkMode ? <Sun className="w-4 h-4 text-amber-400" /> : <Sun className="w-4 h-4 text-slate-500" />}
          </button>

          <details className="relative group pl-2 border-l border-slate-100 dark:border-slate-800">
            <summary className="flex cursor-pointer list-none items-center gap-2 rounded-xl p-1 hover:bg-slate-50 dark:hover:bg-slate-800">
              <div className="w-8 h-8 rounded-xl bg-indigo-600 flex items-center justify-center text-white font-bold text-xs shadow-xs">{initial}</div>
              <span className="hidden max-w-28 truncate sm:inline-block text-xs font-bold text-slate-800 dark:text-slate-200">{user?.display_name}</span>
              <ChevronDown className="w-3.5 h-3.5 text-slate-400 hidden sm:block transition-transform group-open:rotate-180" />
            </summary>
            <div className="absolute right-0 top-11 w-56 rounded-2xl border border-slate-200 bg-white p-2 shadow-xl dark:border-slate-700 dark:bg-slate-900">
              <div className="border-b border-slate-100 px-3 py-2 dark:border-slate-800">
                <div className="truncate text-xs font-extrabold text-slate-800 dark:text-white">{user?.display_name}</div>
                <div className="truncate text-[11px] text-slate-500">{user?.email}</div>
              </div>
              <button type="button" onClick={logout} className="mt-1 flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left text-xs font-bold text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40">
                <LogOut className="h-4 w-4" /> Đăng xuất
              </button>
            </div>
          </details>
        </div>
      </div>
    </header>
  );
};
