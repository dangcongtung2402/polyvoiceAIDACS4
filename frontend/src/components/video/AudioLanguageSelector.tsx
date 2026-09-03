import React from 'react';
import type { VideoLanguageTrack } from '../../types/video';
import { Volume2, Check } from 'lucide-react';

interface AudioLanguageSelectorProps {
  tracks: VideoLanguageTrack[];
  selectedAudioCode: string;
  onSelectAudio: (code: string) => void;
}

export const AudioLanguageSelector: React.FC<AudioLanguageSelectorProps> = ({
  tracks,
  selectedAudioCode,
  onSelectAudio,
}) => {
  const currentTrack = tracks.find((t) => t.code === selectedAudioCode) || tracks[0];

  return (
    <div className="space-y-2.5">
      <div className="flex items-center justify-between">
        <label className="flex items-center gap-1.5 text-xs font-bold text-slate-800 dark:text-slate-100">
          <Volume2 className="w-3.5 h-3.5 text-indigo-600 dark:text-indigo-400" />
          <span>Ngôn ngữ Thuyết minh (Audio)</span>
        </label>
        <span className="text-[11px] font-semibold text-emerald-700 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/60 px-2 py-0.5 rounded border border-emerald-200 dark:border-emerald-800">
          Đang phát: {currentTrack?.flag} {currentTrack?.name}
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {tracks.map((track) => {
          const isSelected = track.code === selectedAudioCode;
          return (
            <button
              key={track.code}
              type="button"
              onClick={() => onSelectAudio(track.code)}
              className={`p-2.5 rounded-xl border text-left flex items-center justify-between transition-colors ${
                isSelected
                  ? 'border-indigo-600 bg-indigo-50/70 dark:bg-indigo-950/40 dark:border-indigo-500'
                  : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800/50'
              }`}
            >
              <div className="flex items-center gap-2">
                <span className="text-lg">{track.flag}</span>
                <span className="text-xs font-bold text-slate-800 dark:text-slate-200">
                  {track.name}
                </span>
              </div>
              {isSelected && <Check className="w-3.5 h-3.5 text-indigo-600 dark:text-indigo-400 stroke-[3]" />}
            </button>
          );
        })}
      </div>
    </div>
  );
};
