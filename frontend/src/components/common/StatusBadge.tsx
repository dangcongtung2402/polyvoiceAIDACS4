import React from 'react';
import type { ProcessingStatus } from '../../types/language';
import { CheckCircle2, Loader2, Clock, AlertTriangle } from 'lucide-react';

interface StatusBadgeProps {
  status: ProcessingStatus;
  percentage?: number;
  showIcon?: boolean;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status, percentage, showIcon = true }) => {
  switch (status) {
    case 'completed':
      return (
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-400 border border-emerald-200 dark:border-emerald-800">
          {showIcon && <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />}
          <span>Hoàn thành</span>
        </span>
      );

    case 'partially_completed':
      return (
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200">
          {showIcon && <AlertTriangle className="w-3.5 h-3.5" />}
          <span>Hoàn thành một phần</span>
        </span>
      );

    case 'processing':
      return (
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-400 border border-amber-200 dark:border-amber-800">
          {showIcon && <Loader2 className="w-3.5 h-3.5 animate-spin text-amber-600 dark:text-amber-400" />}
          <span>Đang xử lý {percentage !== undefined ? `${percentage}%` : ''}</span>
        </span>
      );

    case 'uploaded':
    case 'queued':
    case 'pending':
      return (
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400 border border-slate-200 dark:border-slate-700">
          {showIcon && <Clock className="w-3.5 h-3.5 text-slate-500" />}
          <span>Chờ xử lý</span>
        </span>
      );

    case 'failed':
      return (
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-400 border border-rose-200 dark:border-rose-800">
          {showIcon && <AlertTriangle className="w-3.5 h-3.5 text-rose-600 dark:text-rose-400" />}
          <span>Thất bại</span>
        </span>
      );

    default:
      return null;
  }
};
