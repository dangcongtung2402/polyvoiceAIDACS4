import React from 'react';
import { Link } from 'react-router-dom';

interface LogoProps {
  size?: 'sm' | 'md' | 'lg';
  showSubtitle?: boolean;
}

export const Logo: React.FC<LogoProps> = ({ size = 'md', showSubtitle = true }) => {
  const iconSizeClasses = {
    sm: 'w-8 h-8 text-sm',
    md: 'w-10 h-10 text-base',
    lg: 'w-12 h-12 text-lg',
  };

  const titleSizeClasses = {
    sm: 'text-base',
    md: 'text-lg',
    lg: 'text-xl',
  };

  return (
    <Link to="/create" className="flex items-center gap-3 group focus:outline-none">
      <div
        className={`relative ${iconSizeClasses[size]} rounded-2xl bg-gradient-to-tr from-indigo-600 via-violet-600 to-purple-500 text-white flex items-center justify-center shadow-md shadow-indigo-500/20 group-hover:scale-105 transition-transform duration-200`}
      >
        {/* Simple clean play icon */}
        <svg className="w-5 h-5 fill-current ml-0.5" viewBox="0 0 24 24">
          <path d="M8 5v14l11-7z" />
        </svg>
      </div>

      <div className="flex flex-col text-left">
        <div className={`font-extrabold ${titleSizeClasses[size]} tracking-tight text-slate-900 dark:text-white flex items-center gap-1.5`}>
          <span>POLYVOICE</span>
          <span className="text-indigo-600 dark:text-indigo-400 font-black">
            AI
          </span>
        </div>
        {showSubtitle && (
          <span className="text-[11px] text-slate-400 dark:text-slate-400 font-medium tracking-normal">
            Biến video thành đa ngôn ngữ
          </span>
        )}
      </div>
    </Link>
  );
};
