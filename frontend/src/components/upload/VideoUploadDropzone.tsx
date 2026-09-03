import React, { useRef, useState } from 'react';
import { UploadCloud, FileVideo } from 'lucide-react';
import type { SelectedVideoFile } from '../../types/video';

interface VideoUploadDropzoneProps {
  onSelectFile: (file: SelectedVideoFile) => void;
  onError?: (message: string) => void;
}

const ALLOWED_EXTENSIONS = ['mp4', 'mov', 'avi', 'mkv'];

function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatDuration(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const remainder = Math.floor(seconds % 60);
  return `${minutes.toString().padStart(2, '0')}:${remainder.toString().padStart(2, '0')}`;
}

export const VideoUploadDropzone: React.FC<VideoUploadDropzoneProps> = ({
  onSelectFile,
  onError,
}) => {
  const inputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);

  const selectFile = (file?: File) => {
    if (!file) return;
    const extension = file.name.split('.').pop()?.toLowerCase() ?? '';
    if (!ALLOWED_EXTENSIONS.includes(extension)) {
      onError?.('Chỉ hỗ trợ video MP4, MOV, AVI hoặc MKV.');
      return;
    }
    if (file.size > 2 * 1024 * 1024 * 1024) {
      onError?.('Video vượt quá giới hạn 2 GB.');
      return;
    }
    const previewUrl = URL.createObjectURL(file);
    const video = document.createElement('video');
    video.preload = 'metadata';
    video.onloadedmetadata = () => {
      const duration = Number.isFinite(video.duration) ? video.duration : 0;
      if (duration > 3600) {
        URL.revokeObjectURL(previewUrl);
        onError?.('Video vượt quá giới hạn 60 phút.');
        return;
      }
      onSelectFile({
        file,
        name: file.name,
        size: formatBytes(file.size),
        duration: formatDuration(duration),
        previewUrl,
      });
    };
    video.onerror = () => {
      URL.revokeObjectURL(previewUrl);
      onError?.('Không thể đọc metadata của video đã chọn.');
    };
    video.src = previewUrl;
  };

  return (
    <div
      onDragOver={(event) => {
        event.preventDefault();
        setIsDragging(true);
      }}
      onDragLeave={() => setIsDragging(false)}
      onDrop={(event) => {
        event.preventDefault();
        setIsDragging(false);
        selectFile(event.dataTransfer.files[0]);
      }}
      className={`relative group rounded-2xl border-2 border-dashed p-8 transition-colors text-center flex flex-col items-center justify-center ${
        isDragging
          ? 'border-indigo-600 bg-indigo-50/50 dark:bg-indigo-950/30'
          : 'border-slate-300 dark:border-slate-800 hover:border-slate-400 bg-slate-50/50 dark:bg-slate-900/40'
      }`}
    >
      <input
        ref={inputRef}
        type="file"
        accept=".mp4,.mov,.avi,.mkv,video/mp4,video/quicktime,video/x-msvideo,video/x-matroska"
        className="hidden"
        onChange={(event) => selectFile(event.target.files?.[0])}
      />
      <div className="w-12 h-12 rounded-xl bg-indigo-50 dark:bg-indigo-950/60 flex items-center justify-center text-indigo-600 dark:text-indigo-400 mb-3">
        <UploadCloud className="w-6 h-6" />
      </div>
      <h4 className="text-sm font-bold text-slate-800 dark:text-slate-100 mb-1">
        Kéo & thả video vào đây
      </h4>
      <p className="text-xs text-slate-400 dark:text-slate-500 font-medium mb-3">hoặc</p>
      <button
        type="button"
        onClick={() => inputRef.current?.click()}
        className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs shadow-xs transition-colors focus:outline-none"
      >
        Chọn file video
      </button>
      <div className="mt-4 text-[11px] text-slate-400 dark:text-slate-500 font-medium flex items-center gap-1.5 flex-wrap justify-center">
        <FileVideo className="w-3.5 h-3.5" />
        <span>Hỗ trợ: MP4, MOV, AVI, MKV</span>
        <span>•</span>
        <span>Tối đa 2GB</span>
        <span>•</span>
        <span>Độ dài tối đa 60 phút</span>
      </div>
    </div>
  );
};
