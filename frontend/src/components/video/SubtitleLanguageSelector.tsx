import React from 'react';
import type { VideoLanguageTrack } from '../../types/video';
import { Captions, Check } from 'lucide-react';

interface SubtitleLanguageSelectorProps {
  tracks: VideoLanguageTrack[];
  selectedSubtitleCode: string;
  onSelectSubtitle: (code: string) => void;
}

export const SubtitleLanguageSelector: React.FC<SubtitleLanguageSelectorProps> = ({
  tracks,
  selectedSubtitleCode,
  onSelectSubtitle,
}) => {
  const options = [
    { code: 'off', name: 'Tắt phụ đề', flag: '🚫' },
    ...tracks.map((t) => ({ code: t.code, name: t.name, flag: t.flag })),
  ];

  return (
    <div className="space-y-2.5 pt-1">
      <div className="flex items-center justify-between">
        <label className="flex items-center gap-1.5 text-xs font-bold text-slate-800 dark:text-slate-100">
          <Captions className="w-3.5 h-3.5 text-indigo-600 dark:text-indigo-400" />
          <span>Phụ đề màn hình (Subtitles)</span>
        </label>
        <span className="text-[11px] text-slate-500 dark:text-slate-400 font-medium">
          Chọn độc lập với giọng thuyết minh
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
        {options.map((opt) => {
          const isSelected = opt.code === selectedSubtitleCode;
          return (
            <button
              key={opt.code}
              type="button"
              onClick={() => onSelectSubtitle(opt.code)}
              className={`p-2.5 rounded-xl border text-left flex items-center justify-between transition-colors ${
                isSelected
                  ? 'border-indigo-600 bg-indigo-50/70 dark:bg-indigo-950/40 dark:border-indigo-500'
                  : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800/50'
              }`}
            >
              <div className="flex items-center gap-1.5 overflow-hidden">
                <span className="text-base flex-shrink-0">{opt.flag}</span>
                <span className="text-xs font-bold text-slate-800 dark:text-slate-200 truncate">
                  {opt.name}
                </span>
              </div>
              {isSelected && <Check className="w-3.5 h-3.5 text-indigo-600 dark:text-indigo-400 stroke-[3] flex-shrink-0" />}
            </button>
          );
        })}
      </div>
    </div>
  );
};
