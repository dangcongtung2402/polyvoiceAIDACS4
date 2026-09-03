import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { deleteVideo, listVideos } from '../api/videos';
import { absoluteMediaUrl } from '../api/client';
import { languageInfo } from '../data/languages';
import type { VideoItem } from '../types/video';
import { VideoCard } from '../components/video/VideoCard';
import { PrimaryButton } from '../components/common/PrimaryButton';
import { EmptyState } from '../components/common/EmptyState';
import { Search, Plus, SlidersHorizontal } from 'lucide-react';

function formatDuration(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const remainder = Math.floor(seconds % 60);
  return `${minutes.toString().padStart(2, '0')}:${remainder.toString().padStart(2, '0')}`;
}

function formatBytes(bytes: number): string {
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export const MyVideosPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | 'completed' | 'processing'>('all');
  const [videos, setVideos] = useState<VideoItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [deletingId, setDeletingId] = useState('');

  const handleDelete = async (video: VideoItem) => {
    const confirmed = window.confirm(
      `Xóa “${video.title}”? Video gốc, bản dịch, âm thanh và phụ đề liên quan sẽ bị xóa.`,
    );
    if (!confirmed) return;
    setDeletingId(video.id);
    setError('');
    setNotice('');
    try {
      const result = await deleteVideo(video.id);
      setVideos((current) => current.filter((item) => item.id !== video.id));
      setNotice(`Đã xóa video và giải phóng ${formatBytes(result.freed_bytes)}.`);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Không thể xóa video.');
    } finally {
      setDeletingId('');
    }
  };

  useEffect(() => {
    let active = true;
    const timer = window.setTimeout(() => {
      setLoading(true);
      listVideos(searchQuery, statusFilter === 'all' ? '' : statusFilter)
        .then((items) => {
          if (!active) return;
          setVideos(
            items.map((item) => {
              const source = languageInfo(item.detected_language ?? item.source_language);
              return {
                id: item.id,
                title: item.title,
                thumbnail: absoluteMediaUrl(item.thumbnail_url),
                videoUrl: absoluteMediaUrl(item.original_video_url),
                duration: formatDuration(item.duration_seconds),
                fileSize: formatBytes(item.file_size),
                createdAt: item.created_at,
                originalLanguage: {
                  code: source.code,
                  name: source.name,
                  flag: source.flag,
                },
                targetLanguages: item.target_languages.map(
                  (code) => languageInfo(code).flag,
                ),
                status: item.status,
                progressPercentage: item.overall_progress,
                currentStepMessage: item.current_step ?? undefined,
                languageTracks: [],
                subtitles: {},
              };
            }),
          );
          setError('');
        })
        .catch((requestError: unknown) => {
          if (active) {
            setError(requestError instanceof Error ? requestError.message : 'Không thể tải video.');
          }
        })
        .finally(() => active && setLoading(false));
    }, 300);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [searchQuery, statusFilter]);

  return (
    <div className="space-y-6 pb-12 animate-fade-in">
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">Video của tôi</h1>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            Quản lý và xem lại tất cả video đã xử lý bằng PolyVoice AI.
          </p>
        </div>
        <PrimaryButton icon={<Plus className="w-4 h-4 stroke-[3]" />} onClick={() => navigate('/create')} className="rounded-full shadow-md shadow-indigo-500/20 px-5 py-2.5">
          Tạo video mới
        </PrimaryButton>
      </div>

      <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-100 dark:border-slate-800 p-3 shadow-xs flex flex-col sm:flex-row items-center justify-between gap-3">
        <div className="relative w-full sm:w-80">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-2.5 pointer-events-none" />
          <input
            type="text"
            value={searchQuery}
            onChange={(event) => setSearchQuery(event.target.value)}
            placeholder="Tìm video..."
            className="w-full pl-9 pr-3.5 py-2 rounded-xl border border-slate-100 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-950 text-slate-800 dark:text-slate-100 text-xs font-semibold focus:outline-none focus:ring-1 focus:ring-indigo-600"
          />
        </div>
        <div className="flex items-center gap-2 w-full sm:w-auto overflow-x-auto">
          <div className="p-2 rounded-xl border border-slate-100 text-slate-400"><SlidersHorizontal className="w-4 h-4" /></div>
          {(['all', 'completed', 'processing'] as const).map((status) => (
            <button
              key={status}
              type="button"
              onClick={() => setStatusFilter(status)}
              className={`px-4 py-1.5 rounded-xl text-xs font-bold transition-all ${
                statusFilter === status
                  ? 'bg-indigo-50/90 text-indigo-600 border border-indigo-100/60'
                  : 'text-slate-600 hover:bg-slate-50'
              }`}
            >
              {status === 'all' ? 'Tất cả' : status === 'completed' ? 'Hoàn thành' : 'Đang xử lý'}
            </button>
          ))}
        </div>
      </div>

      {notice && <p className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs font-semibold text-emerald-700">{notice}</p>}

      {error ? (
        <p className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs font-semibold text-rose-700">{error}</p>
      ) : loading ? (
        <div className="py-12 text-center text-sm font-semibold text-slate-500">Đang tải video...</div>
      ) : videos.length > 0 ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {videos.map((video) => (
            <VideoCard
              key={video.id}
              video={video}
              deleting={deletingId === video.id}
              onDelete={handleDelete}
            />
          ))}
        </div>
      ) : (
        <EmptyState
          title={searchQuery || statusFilter !== 'all' ? 'Không tìm thấy video phù hợp' : 'Chưa có video'}
          description={searchQuery || statusFilter !== 'all' ? 'Không có video nào khớp với từ khóa hoặc bộ lọc hiện tại.' : 'Hãy tạo video đầu tiên để bắt đầu với PolyVoice AI.'}
        />
      )}
    </div>
  );
};
