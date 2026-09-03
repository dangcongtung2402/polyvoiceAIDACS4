import React from 'react';
import { Trash2, FileCheck, Clock, HardDrive } from 'lucide-react';

interface VideoPreviewCardProps {
  fileName: string;
  fileSize: string;
  duration: string;
  previewUrl?: string;
  onRemove: () => void;
}

export const VideoPreviewCard: React.FC<VideoPreviewCardProps> = ({
  fileName,
  fileSize,
  duration,
  previewUrl,
  onRemove,
}) => {
  return (
    <div className="relative rounded-2xl border border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-slate-900 p-4 flex flex-col sm:flex-row items-center gap-4">
      {/* Thumbnail */}
      <div className="relative w-full sm:w-28 h-20 rounded-xl overflow-hidden shadow-xs flex-shrink-0">
        {previewUrl ? (
          <video src={previewUrl} muted preload="metadata" className="w-full h-full object-cover" />
        ) : (
          <div className="w-full h-full bg-slate-800 flex items-center justify-center text-white text-xs">
            Video
          </div>
        )}
        <span className="absolute bottom-1 right-1 px-1.5 py-0.5 rounded bg-slate-950/80 text-white text-[10px] font-mono font-bold">
          {duration}
        </span>
      </div>

      {/* Info */}
      <div className="flex-1 w-full text-left space-y-1">
        <div className="flex items-center gap-2">
          <FileCheck className="w-4 h-4 text-emerald-600" />
          <h4 className="font-bold text-slate-800 dark:text-slate-100 text-sm truncate">
            {fileName}
          </h4>
        </div>
        <p className="text-xs text-slate-500 dark:text-slate-400">Video đã sẵn sàng để xử lý AI</p>

        <div className="flex items-center gap-4 text-xs font-semibold text-slate-500 dark:text-slate-400 pt-1">
          <div className="flex items-center gap-1">
            <HardDrive className="w-3.5 h-3.5 text-slate-400" />
            <span>{fileSize}</span>
          </div>
          <div className="flex items-center gap-1">
            <Clock className="w-3.5 h-3.5 text-slate-400" />
            <span>{duration}</span>
          </div>
        </div>
      </div>

      {/* Remove button */}
      <button
        type="button"
        onClick={onRemove}
        className="p-2 text-slate-400 hover:text-rose-600 dark:hover:text-rose-400 hover:bg-slate-200 dark:hover:bg-slate-800 rounded-lg transition-colors self-end sm:self-center"
        title="Xóa video"
      >
        <Trash2 className="w-4 h-4" />
      </button>
    </div>
  );
};
