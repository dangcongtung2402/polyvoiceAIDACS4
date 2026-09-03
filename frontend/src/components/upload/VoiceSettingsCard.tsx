import React, { useEffect, useMemo, useRef, useState } from 'react';
import { ChevronDown, LoaderCircle, Play, Volume2 } from 'lucide-react';
import type { Language } from '../../types/language';
import type { TargetVoiceSetting, Voice } from '../../types/voice';
import { createVoicePreview, getVoices } from '../../api/voices';

interface VoiceSettingsCardProps {
  language: Language;
  value: TargetVoiceSetting;
  onChange: (value: TargetVoiceSetting) => void;
}

const RATE_OPTIONS = [
  { value: -20, label: '-20%' },
  { value: -10, label: '-10%' },
  { value: 0, label: 'Normal' },
  { value: 10, label: '+10%' },
  { value: 20, label: '+20%' },
];

function localeLabel(locale: string): string {
  try {
    const parsed = new Intl.Locale(locale);
    const languages = new Intl.DisplayNames(['en'], { type: 'language' });
    const regions = new Intl.DisplayNames(['en'], { type: 'region' });
    const language = languages.of(parsed.language) ?? parsed.language;
    return parsed.region
      ? `${language} (${regions.of(parsed.region) ?? parsed.region})`
      : language;
  } catch {
    return locale;
  }
}

export const VoiceSettingsCard: React.FC<VoiceSettingsCardProps> = ({
  language,
  value,
  onChange,
}) => {
  const [voices, setVoices] = useState<Voice[]>([]);
  const [loading, setLoading] = useState(true);
  const [previewing, setPreviewing] = useState(false);
  const [error, setError] = useState('');
  const audioRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    let active = true;
    getVoices(language.code)
      .then((items) => {
        if (!active) return;
        setVoices(items);
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(
            requestError instanceof Error
              ? requestError.message
              : 'Không thể tải danh sách giọng đọc.',
          );
        }
      })
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
      audioRef.current?.pause();
    };
  }, [language.code]);

  useEffect(() => {
    if (!value.voiceId && voices.length > 0) {
      const preferred = voices.find((voice) => voice.recommended) ?? voices[0];
      onChange({ ...value, voiceId: preferred.id });
    }
  }, [onChange, value, voices]);

  const selectedVoice = useMemo(
    () => voices.find((voice) => voice.id === value.voiceId),
    [voices, value.voiceId],
  );

  const playPreview = async () => {
    if (!value.voiceId) return;
    setPreviewing(true);
    setError('');
    try {
      const url = await createVoicePreview(
        language.code,
        value.voiceId,
        value.speechRate,
      );
      audioRef.current?.pause();
      const audio = new Audio(url);
      audioRef.current = audio;
      audio.addEventListener('ended', () => setPreviewing(false), { once: true });
      await audio.play();
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : 'Không thể phát bản nghe thử.',
      );
      setPreviewing(false);
    }
  };

  return (
    <div className="rounded-2xl border border-indigo-100 bg-indigo-50/40 p-4 space-y-3">
      <div className="flex items-center gap-2">
        <span className="text-xl">{language.flag}</span>
        <div>
          <div className="text-xs font-extrabold text-slate-900">{language.name}</div>
          <div className="text-[11px] font-medium text-slate-500">Thiết lập giọng thuyết minh</div>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-[minmax(0,1fr)_auto_auto] gap-2.5 items-end">
        <label className="space-y-1">
          <span className="text-[11px] font-bold text-slate-600">Voice</span>
          <div className="relative">
            <select
              value={value.voiceId}
              disabled={loading || voices.length === 0}
              onChange={(event) => onChange({ ...value, voiceId: event.target.value })}
              className="w-full appearance-none rounded-xl border border-slate-200 bg-white px-3 py-2.5 pr-8 text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500 disabled:bg-slate-100 disabled:text-slate-400"
            >
              {loading && <option>Đang tải voice từ Azure...</option>}
              {!loading && voices.length === 0 && <option>Không có voice phù hợp</option>}
              {voices.map((voice) => (
                <option key={voice.id} value={voice.id}>
                  {voice.display_name} · {voice.gender} · {localeLabel(voice.locale)}
                </option>
              ))}
            </select>
            {loading ? (
              <LoaderCircle className="absolute right-3 top-2.5 h-4 w-4 animate-spin text-indigo-500" />
            ) : (
              <ChevronDown className="pointer-events-none absolute right-3 top-2.5 h-4 w-4 text-slate-400" />
            )}
          </div>
        </label>

        <button
          type="button"
          disabled={!selectedVoice || previewing}
          onClick={playPreview}
          className="inline-flex h-[38px] items-center justify-center gap-1.5 rounded-xl border border-indigo-200 bg-white px-3 text-xs font-bold text-indigo-600 transition-colors hover:bg-indigo-50 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {previewing ? (
            <LoaderCircle className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <Play className="h-3.5 w-3.5 fill-current" />
          )}
          Nghe thử
        </button>

        <label className="space-y-1">
          <span className="text-[11px] font-bold text-slate-600">Speed</span>
          <div className="relative">
            <select
              value={value.speechRate}
              onChange={(event) =>
                onChange({ ...value, speechRate: Number(event.target.value) })
              }
              className="h-[38px] appearance-none rounded-xl border border-slate-200 bg-white pl-3 pr-8 text-xs font-bold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              {RATE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>{option.label}</option>
              ))}
            </select>
            <ChevronDown className="pointer-events-none absolute right-2.5 top-2.5 h-4 w-4 text-slate-400" />
          </div>
        </label>
      </div>

      {selectedVoice && (
        <div className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
          <Volume2 className="h-3.5 w-3.5 text-indigo-500" />
          <span>{selectedVoice.display_name}</span>
          <span>·</span>
          <span>{selectedVoice.gender}</span>
          <span>·</span>
          <span>{localeLabel(selectedVoice.locale)}</span>
        </div>
      )}
      {error && <p className="text-[11px] font-semibold text-rose-600">{error}</p>}
    </div>
  );
};
