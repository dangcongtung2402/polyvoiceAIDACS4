import React from 'react';
import type { VideoItem } from '../../types/video';
import { Play, ArrowRight, MapPin, Clock, CheckCircle2, Loader2, AlertTriangle, Trash2 } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

interface VideoCardProps {
  video: VideoItem;
  deleting?: boolean;
  onDelete?: (video: VideoItem) => void;
}

export const VideoCard: React.FC<VideoCardProps> = ({ video, deleting = false, onDelete }) => {
  const navigate = useNavigate();

  const handleAction = () => {
    if (video.status === 'completed' || video.status === 'partially_completed') {
      navigate(`/video/${video.id}`);
    } else {
      navigate(`/processing/${video.id}`);
    }
  };

  return (
    <div className="group rounded-2xl border border-slate-100 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden shadow-xs hover:shadow-md transition-all duration-200 flex flex-col">
      {/* Thumbnail Header */}
      <div className="relative aspect-video w-full overflow-hidden bg-slate-950">
        {video.thumbnail ? (
          <img
            src={video.thumbnail}
            alt={video.title}
            className="w-full h-full object-cover group-hover:scale-102 transition-transform duration-300"
          />
        ) : (
          <div className="flex h-full w-full items-center justify-center text-xs font-bold text-slate-400">
            Chưa có thumbnail
          </div>
        )}

        <button
          type="button"
          disabled={deleting || video.status === 'processing' || video.status === 'queued'}
          onClick={() => onDelete?.(video)}
          title={video.status === 'processing' || video.status === 'queued' ? 'Không thể xóa khi đang xử lý' : 'Xóa video'}
          className="absolute left-3 top-3 z-20 grid h-8 w-8 place-items-center rounded-lg border border-white/20 bg-slate-950/70 text-white backdrop-blur-sm transition hover:bg-rose-600 disabled:cursor-not-allowed disabled:opacity-50"
          aria-label={`Xóa ${video.title}`}
        >
          {deleting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
        </button>

        {/* Floating Top Right Status Badge */}
        <div className="absolute top-3 right-3 z-10">
          {video.status === 'completed' ? (
            <div className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/95 dark:bg-slate-900/90 text-emerald-600 dark:text-emerald-400 font-bold text-xs shadow-xs border border-emerald-100 dark:border-emerald-900/50 backdrop-blur-xs">
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>Hoàn thành</span>
            </div>
          ) : video.status === 'partially_completed' ? (
            <div className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/95 text-amber-700 font-bold text-xs shadow-xs border border-amber-200 backdrop-blur-xs">
              <AlertTriangle className="w-3.5 h-3.5" />
              <span>Hoàn thành một phần</span>
            </div>
          ) : video.status === 'failed' ? (
            <div className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/95 text-rose-700 font-bold text-xs shadow-xs border border-rose-200 backdrop-blur-xs">
              <AlertTriangle className="w-3.5 h-3.5" />
              <span>Thất bại</span>
            </div>
          ) : video.status === 'processing' ? (
            <div className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/95 dark:bg-slate-900/90 text-amber-600 dark:text-amber-400 font-bold text-xs shadow-xs border border-amber-100 dark:border-amber-900/50 backdrop-blur-xs">
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
              <span>Đang xử lý {video.progressPercentage}%</span>
            </div>
          ) : (
            <div className="flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/95 text-slate-600 font-bold text-xs shadow-xs border border-slate-200 backdrop-blur-xs">
              <Clock className="w-3.5 h-3.5" />
              <span>Chờ xử lý</span>
            </div>
          )}
        </div>

        {/* Bottom Left Location Badge */}
        {video.locationTag && (
          <div className="absolute bottom-3 left-3 z-10 flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-950/75 text-white text-[11px] font-medium backdrop-blur-xs">
            <MapPin className="w-3 h-3 text-slate-200" />
            <span>{video.locationTag}</span>
          </div>
        )}

        {/* Bottom Right Duration Badge */}
        <div className="absolute bottom-3 right-3 z-10 flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-950/75 text-white text-[11px] font-mono font-bold backdrop-blur-xs">
          <Clock className="w-3 h-3 text-slate-200" />
          <span>{video.duration}</span>
        </div>
      </div>

      {/* Content Body */}
      <div className="p-5 flex-1 flex flex-col justify-between space-y-4">
        <div className="space-y-1.5">
          <h3 className="font-extrabold text-base text-slate-900 dark:text-slate-100 group-hover:text-indigo-600 dark:group-hover:text-indigo-400 transition-colors line-clamp-1">
            {video.title}
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 line-clamp-2 leading-relaxed">
            {video.description || 'Hành trình trải nghiệm vẻ đẹp và văn hóa Việt Nam.'}
          </p>
        </div>

        {/* Metadata Section */}
        <div className="grid grid-cols-2 gap-2 pt-2 border-t border-slate-100 dark:border-slate-800/80 text-xs">
          <div>
            <span className="text-[11px] text-slate-400 font-medium block mb-0.5">Ngôn ngữ gốc:</span>
            <div className="font-extrabold text-slate-800 dark:text-slate-200 flex items-center gap-1">
              <span>{video.originalLanguage.flag}</span>
              <span>{video.originalLanguage.name}</span>
            </div>
          </div>

          <div>
            <span className="text-[11px] text-slate-400 font-medium block mb-0.5">Đã dịch:</span>
            <div className="font-extrabold text-slate-800 dark:text-slate-200 flex items-center gap-1.5 flex-wrap">
              {video.targetLanguages.map((code) => (
                <span key={code} className="tracking-tight">
                  {code}
                </span>
              ))}
            </div>
          </div>
        </div>

        {/* Action Button */}
        <button
          type="button"
          onClick={handleAction}
          className={`w-full py-2.5 px-4 rounded-xl font-bold text-xs flex items-center justify-center gap-2 transition-colors ${
            video.status === 'completed' || video.status === 'partially_completed'
              ? 'bg-indigo-50/80 hover:bg-indigo-100 text-indigo-600 dark:bg-indigo-950/60 dark:hover:bg-indigo-900/60 dark:text-indigo-400'
              : 'bg-amber-50/80 hover:bg-amber-100 text-amber-700 dark:bg-amber-950/60 dark:hover:bg-amber-900/60 dark:text-amber-400'
          }`}
        >
          {video.status === 'completed' || video.status === 'partially_completed' ? (
            <>
              <Play className="w-3.5 h-3.5 fill-current" />
              <span>Xem video</span>
            </>
          ) : (
            <>
              <span>Xem tiến trình</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </>
          )}
        </button>
      </div>
    </div>
  );
};
