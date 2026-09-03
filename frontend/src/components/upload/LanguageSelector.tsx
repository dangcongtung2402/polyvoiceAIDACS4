import React from 'react';
import { Captions, ChevronDown, Languages } from 'lucide-react';
import { AVAILABLE_LANGUAGES } from '../../data/languages';
import type { TargetVoiceSetting } from '../../types/voice';
import { VoiceSettingsCard } from './VoiceSettingsCard';

interface LanguageSelectorProps {
  selectedLanguageId: string;
  onSelectLanguage: (id: string) => void;
  excludedLanguageId?: string;
  generateSubtitles: boolean;
  onToggleSubtitles: (value: boolean) => void;
  voiceSettings: Record<string, TargetVoiceSetting>;
  onVoiceSettingChange: (languageId: string, value: TargetVoiceSetting) => void;
}

export const LanguageSelector: React.FC<LanguageSelectorProps> = ({
  selectedLanguageId,
  onSelectLanguage,
  excludedLanguageId,
  generateSubtitles,
  onToggleSubtitles,
  voiceSettings,
  onVoiceSettingChange,
}) => {
  const selectedLanguage = AVAILABLE_LANGUAGES.find(
    (language) => language.id === selectedLanguageId,
  );

  return (
    <div className="space-y-4">
      <div className="space-y-1.5">
        <label htmlFor="target-language" className="text-xs font-bold text-slate-700">
          Ngôn ngữ đích
        </label>
        <div className="relative">
          <Languages className="w-4 h-4 text-indigo-500 absolute left-4 top-3.5 pointer-events-none" />
          <select
            id="target-language"
            value={selectedLanguageId}
            onChange={(event) => onSelectLanguage(event.target.value)}
            className="w-full appearance-none pl-11 pr-10 py-3 rounded-xl border border-slate-200 bg-white text-slate-800 text-sm font-bold focus:outline-none focus:ring-2 focus:ring-indigo-500 shadow-xs cursor-pointer"
          >
            {AVAILABLE_LANGUAGES.map((language) => (
              <option
                key={language.id}
                value={language.id}
                disabled={language.id === excludedLanguageId}
              >
                {language.flag} {language.nativeName} — {language.name}
              </option>
            ))}
          </select>
          <ChevronDown className="w-4 h-4 text-slate-400 absolute right-4 top-3.5 pointer-events-none" />
        </div>
        <p className="text-[11px] text-slate-500">
          Mỗi lần xử lý tạo một bản thuyết minh ở một ngôn ngữ đích.
        </p>
      </div>

      {selectedLanguage && (
        <VoiceSettingsCard
          key={selectedLanguage.id}
          language={selectedLanguage}
          value={voiceSettings[selectedLanguage.id] ?? { voiceId: '', speechRate: 0 }}
          onChange={(value) => onVoiceSettingChange(selectedLanguage.id, value)}
        />
      )}

      <div className="pt-2 flex items-center justify-between p-3.5 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-lg bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400">
            <Captions className="w-4 h-4" />
          </div>
          <div>
            <div className="text-xs font-bold text-slate-800 dark:text-slate-100">
              Tạo phụ đề cùng ngôn ngữ
            </div>
            <div className="text-[11px] text-slate-500 dark:text-slate-400">
              Tự động đồng bộ phụ đề khớp với giọng đọc thuyết minh được tạo
            </div>
          </div>
        </div>

        <button
          type="button"
          aria-label="Bật hoặc tắt phụ đề"
          aria-pressed={generateSubtitles}
          onClick={() => onToggleSubtitles(!generateSubtitles)}
          className={`relative inline-flex h-5 w-9 flex-shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none ${
            generateSubtitles ? 'bg-indigo-600' : 'bg-slate-300 dark:bg-slate-700'
          }`}
        >
          <span
            className={`pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow ring-0 transition duration-200 ease-in-out ${
              generateSubtitles ? 'translate-x-4' : 'translate-x-0'
            }`}
          />
        </button>
      </div>
    </div>
  );
};
