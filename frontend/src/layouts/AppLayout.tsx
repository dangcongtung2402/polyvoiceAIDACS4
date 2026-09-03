import React, { useState, useEffect } from 'react';
import { Outlet } from 'react-router-dom';
import { Header } from '../components/common/Header';

export const AppLayout: React.FC = () => {
  // Default to light mode (false) unless user explicitly toggles
  const [darkMode, setDarkMode] = useState<boolean>(() => {
    return localStorage.getItem('polyvoice_theme') === 'dark';
  });

  useEffect(() => {
    if (darkMode) {
      document.documentElement.classList.add('dark');
      localStorage.setItem('polyvoice_theme', 'dark');
    } else {
      document.documentElement.classList.remove('dark');
      localStorage.setItem('polyvoice_theme', 'light');
    }
  }, [darkMode]);

  const toggleDarkMode = () => {
    setDarkMode(!darkMode);
  };

  return (
    <div className="min-h-screen bg-[#f8fafc] text-slate-800 flex flex-col font-sans transition-colors duration-200">
      {/* App Top Header */}
      <Header darkMode={darkMode} onToggleDarkMode={toggleDarkMode} />

      {/* Main Container */}
      <main className="flex-1 w-full max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <Outlet />
      </main>

      {/* Minimal Clean Footer */}
      <footer className="border-t border-slate-100 bg-white py-6 text-center text-xs text-slate-400 font-medium">
        <div className="max-w-7xl mx-auto px-4 flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <span className="font-extrabold text-slate-700">POLYVOICE AI</span>
            <span>— Hệ thống tạo thuyết minh & phụ đề đa ngôn ngữ cho video văn hóa - du lịch</span>
          </div>
          <div>© 2026 PolyVoice AI. Built for Vietnam Tourism Innovation.</div>
        </div>
      </footer>
    </div>
  );
};
