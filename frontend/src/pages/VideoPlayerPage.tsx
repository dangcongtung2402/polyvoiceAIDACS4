import React, { useEffect, useMemo, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { getVideoResult } from '../api/videos';
import { absoluteMediaUrl } from '../api/client';
import { languageInfo } from '../data/languages';
import type { ApiVideoResult, VideoLanguageTrack } from '../types/video';
import { VideoPlayer } from '../components/video/VideoPlayer';
import { AudioLanguageSelector } from '../components/video/AudioLanguageSelector';
import { SubtitleLanguageSelector } from '../components/video/SubtitleLanguageSelector';
import { ExportModal } from '../components/video/ExportModal';
import { PrimaryButton } from '../components/common/PrimaryButton';
import { Download, ArrowLeft, Globe, Radio, CheckCircle2, Sparkles } from 'lucide-react';

function formatDuration(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const remainder = Math.floor(seconds % 60);
  return `${minutes.toString().padStart(2, '0')}:${remainder.toString().padStart(2, '0')}`;
}

export const VideoPlayerPage: React.FC = () => {
  const { id = '' } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [result, setResult] = useState<ApiVideoResult | null>(null);
  const [selectedAudioCode, setSelectedAudioCode] = useState('');
  const [selectedSubtitleCode, setSelectedSubtitleCode] = useState('off');
  const [isExportModalOpen, setIsExportModalOpen] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    getVideoResult(id)
      .then((data) => {
        if (!active) return;
        setResult(data);
        const preferredAudio = data.audio_tracks.find((track) => !track.is_original) ?? data.audio_tracks[0];
        const preferredSubtitle = data.subtitle_tracks.find((track) => track.is_original) ?? data.subtitle_tracks[0];
        setSelectedAudioCode(preferredAudio?.language_code ?? '');
        setSelectedSubtitleCode(preferredSubtitle?.language_code ?? 'off');
      })
      .catch((requestError: unknown) => {
        if (active) setError(requestError instanceof Error ? requestError.message : 'Không thể tải kết quả.');
      });
    return () => {
      active = false;
    };
  }, [id]);

  const audioTracks = useMemo<VideoLanguageTrack[]>(
    () =>
      result?.audio_tracks.map((track) => {
        const info = languageInfo(track.language_code);
        return {
          code: track.language_code,
          name: info.name,
          flag: info.flag,
          status: track.is_original ? 'original' : 'ready',
          videoUrl: absoluteMediaUrl(track.video_url),
          voiceId: track.voice_id ?? undefined,
          voiceDisplayName: track.voice_display_name ?? undefined,
        };
      }) ?? [],
    [result],
  );
  const subtitleTracks = useMemo<VideoLanguageTrack[]>(
    () =>
      result?.subtitle_tracks.map((track) => {
        const info = languageInfo(track.language_code);
        return {
          code: track.language_code,
          name: info.name,
          flag: info.flag,
          status: track.is_original ? 'original' : 'ready',
          subtitleUrl: absoluteMediaUrl(track.url),
        };
      }) ?? [],
    [result],
  );

  if (error) {
    return <div className="rounded-2xl border border-rose-200 bg-rose-50 p-5 text-sm font-semibold text-rose-700">{error}</div>;
  }
  if (!result) {
    return <div className="py-16 text-center text-sm font-semibold text-slate-500">Đang tải kết quả video...</div>;
  }
  if (audioTracks.length === 0) {
    return <div className="rounded-2xl border border-rose-200 bg-rose-50 p-5 text-sm font-semibold text-rose-700">Kết quả không có file audio/video hợp lệ để phát.</div>;
  }

  const activeAudio = audioTracks.find((track) => track.code === selectedAudioCode) ?? audioTracks[0];
  const activeSubtitle = subtitleTracks.find((track) => track.code === selectedSubtitleCode);

  return (
    <div className="space-y-6 pb-12 animate-fade-in">
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <button type="button" onClick={() => navigate('/videos')} className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-500 hover:text-indigo-600 transition-colors">
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>Quay lại danh sách video</span>
        </button>
        <div className="flex items-center gap-3">
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-100 text-xs font-bold">
            <CheckCircle2 className="w-3.5 h-3.5" />
            <span>{result.status === 'partially_completed' ? 'Hoàn thành một phần' : 'Đã xử lý thành công'}</span>
          </div>
          <PrimaryButton icon={<Download className="w-4 h-4" />} onClick={() => setIsExportModalOpen(true)}>Xuất video</PrimaryButton>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-8 space-y-4">
          <VideoPlayer
            src={activeAudio.videoUrl ?? ''}
            poster={absoluteMediaUrl(result.thumbnail_url)}
            activeAudioLangName={activeAudio.name}
            activeAudioLangFlag={activeAudio.flag}
            subtitleUrl={activeSubtitle?.subtitleUrl}
            activeSubtitleLangName={activeSubtitle?.name}
          />
          <div className="rounded-3xl bg-white border border-slate-100 p-5 shadow-xs space-y-3">
            <h1 className="text-lg sm:text-xl font-extrabold text-slate-900">{result.title}</h1>
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-500">
              <span>⏱️ {formatDuration(result.duration_seconds)}</span>
              <span>•</span>
              <span>{result.width}×{result.height}</span>
            </div>
            <div className="p-3.5 rounded-2xl bg-indigo-50/70 border border-indigo-100 flex items-center gap-2.5">
              <Radio className="w-4 h-4 text-indigo-600" />
              <div className="text-xs font-bold text-slate-800">
                Audio: <strong className="text-indigo-600">{activeAudio.flag} {activeAudio.name}</strong>
                {' · '}Phụ đề: <strong className="text-indigo-600">{activeSubtitle ? `${activeSubtitle.flag} ${activeSubtitle.name}` : 'Tắt'}</strong>
              </div>
            </div>
          </div>
        </div>

        <div className="lg:col-span-4 space-y-4">
          <div className="rounded-3xl bg-white border border-slate-100 p-5 shadow-xs space-y-5">
            <div className="space-y-0.5 border-b border-slate-100 pb-3">
              <div className="inline-flex items-center gap-1 text-indigo-600 text-[11px] font-extrabold uppercase"><Sparkles className="w-3 h-3" /> MULTILINGUAL CONTROLS</div>
              <h2 className="text-base font-extrabold text-slate-900">Ngôn ngữ video</h2>
            </div>
            <AudioLanguageSelector tracks={audioTracks} selectedAudioCode={activeAudio.code} onSelectAudio={setSelectedAudioCode} />
            <SubtitleLanguageSelector tracks={subtitleTracks} selectedSubtitleCode={selectedSubtitleCode} onSelectSubtitle={setSelectedSubtitleCode} />
            <div className="space-y-2 pt-3 border-t border-slate-100">
              <h3 className="text-xs font-bold text-slate-700 uppercase tracking-wider flex items-center gap-1.5"><Globe className="w-3.5 h-3.5 text-indigo-500" /> Trạng thái ngôn ngữ</h3>
              {audioTracks.map((track) => (
                <div key={track.code} className="flex items-center justify-between p-2.5 rounded-xl bg-slate-50 border border-slate-100 text-xs">
                  <span className="font-bold text-slate-800">{track.flag} {track.name}</span>
                  <span className="text-emerald-600 font-semibold">Sẵn sàng</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      <ExportModal
        isOpen={isExportModalOpen}
        onClose={() => setIsExportModalOpen(false)}
        audioLangName={activeAudio.name}
        subtitleLangName={activeSubtitle?.name ?? 'Tắt phụ đề'}
        videoUrl={activeAudio.videoUrl ?? ''}
        fileName={`${result.title}-${activeAudio.code}.mp4`}
      />
    </div>
  );
};
