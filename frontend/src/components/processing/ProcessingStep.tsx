import React from 'react';
import type { StepItem } from '../../types/language';
import { CheckCircle2, Loader2, Circle, AlertTriangle } from 'lucide-react';

interface ProcessingStepProps {
  step: StepItem;
  isLast?: boolean;
}

export const ProcessingStep: React.FC<ProcessingStepProps> = ({ step, isLast = false }) => {
  return (
    <div className="relative flex items-start gap-3.5">
      {/* Connecting line */}
      {!isLast && (
        <div
          className={`absolute left-[15px] top-8 bottom-0 w-0.5 ${
            step.status === 'completed'
              ? 'bg-emerald-500'
              : step.status === 'processing'
              ? 'bg-amber-400'
              : 'bg-slate-200 dark:bg-slate-800'
          }`}
        />
      )}

      {/* Step status icon badge */}
      <div className="relative z-10 flex-shrink-0 mt-0.5">
        {step.status === 'completed' && (
          <div className="w-8 h-8 rounded-lg bg-emerald-50 dark:bg-emerald-950/80 border border-emerald-200 dark:border-emerald-800 flex items-center justify-center text-emerald-600 dark:text-emerald-400">
            <CheckCircle2 className="w-4 h-4 stroke-[2.5]" />
          </div>
        )}

        {step.status === 'processing' && (
          <div className="w-8 h-8 rounded-lg bg-amber-50 dark:bg-amber-950/80 border border-amber-200 dark:border-amber-800 flex items-center justify-center text-amber-600 dark:text-amber-400">
            <Loader2 className="w-4 h-4 animate-spin" />
          </div>
        )}

        {step.status === 'pending' && (
          <div className="w-8 h-8 rounded-lg bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 flex items-center justify-center text-slate-400">
            <Circle className="w-3.5 h-3.5" />
          </div>
        )}

        {step.status === 'failed' && (
          <div className="w-8 h-8 rounded-lg bg-rose-50 dark:bg-rose-950/80 border border-rose-200 dark:border-rose-800 flex items-center justify-center text-rose-600 dark:text-rose-400">
            <AlertTriangle className="w-4 h-4" />
          </div>
        )}
      </div>

      {/* Step detail */}
      <div className="flex-1 pt-0.5 pb-5">
        <div className="flex items-center justify-between">
          <h4
            className={`font-bold text-xs ${
              step.status === 'completed'
                ? 'text-slate-800 dark:text-slate-200'
                : step.status === 'processing'
                ? 'text-amber-600 dark:text-amber-400 font-extrabold'
                : 'text-slate-400 dark:text-slate-500'
            }`}
          >
            {step.title}
          </h4>

          {step.status === 'processing' && step.progress !== undefined && (
            <span className="text-[11px] font-extrabold text-amber-700 dark:text-amber-400 bg-amber-50 dark:bg-amber-950/80 px-2 py-0.5 rounded border border-amber-200 dark:border-amber-800">
              {step.progress}%
            </span>
          )}

          {step.status === 'completed' && (
            <span className="text-[11px] font-semibold text-emerald-600 dark:text-emerald-400">
              Hoàn thành
            </span>
          )}
        </div>

        {step.status === 'processing' && (
          <div className="mt-1.5 w-full bg-slate-100 dark:bg-slate-800 rounded-full h-1.5 overflow-hidden">
            <div
              className="bg-amber-500 h-full rounded-full transition-all duration-300"
              style={{ width: `${step.progress || 50}%` }}
            />
          </div>
        )}
      </div>
    </div>
  );
};
