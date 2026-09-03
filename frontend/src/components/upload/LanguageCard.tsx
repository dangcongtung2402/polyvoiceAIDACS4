import React from 'react';
import type { Language } from '../../types/language';
import { Check } from 'lucide-react';

interface LanguageCardProps {
  language: Language;
  selected: boolean;
  onToggle: (id: string) => void;
}

export const LanguageCard: React.FC<LanguageCardProps> = ({
  language,
  selected,
  onToggle,
}) => {
  return (
    <button
      type="button"
      onClick={() => onToggle(language.id)}
      className={`group relative p-3 rounded-xl border text-left transition-all duration-150 flex items-center justify-between focus:outline-none ${
        selected
          ? 'border-indigo-600 bg-indigo-50/70 dark:bg-indigo-950/40 dark:border-indigo-500'
          : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:border-slate-300 dark:hover:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800/50'
      }`}
    >
      <div className="flex items-center gap-2.5">
        {/* Emoji Flag */}
        <span className="text-xl leading-none">{language.flag}</span>
        
        <div>
          <div className="font-bold text-slate-800 dark:text-slate-100 text-xs leading-tight">
            {language.name}
          </div>
          <div className="text-[11px] text-slate-500 dark:text-slate-400 font-medium">
            {language.nativeName}
          </div>
        </div>
      </div>

      {/* Checkbox Icon */}
      <div
        className={`w-4 h-4 rounded flex items-center justify-center transition-colors ${
          selected
            ? 'bg-indigo-600 text-white'
            : 'border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 group-hover:border-slate-400'
        }`}
      >
        {selected && <Check className="w-3 h-3 stroke-[3]" />}
      </div>
    </button>
  );
};
