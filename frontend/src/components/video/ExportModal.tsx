import React from 'react';
import { X, Download, Volume2, Captions } from 'lucide-react';

interface ExportModalProps {
  isOpen: boolean;
  onClose: () => void;
  audioLangName: string;
  subtitleLangName: string;
  videoUrl: string;
  fileName: string;
}

function safeDownloadName(value: string): string {
  const printable = [...value].filter((character) => character.charCodeAt(0) >= 32).join('');
  return printable.replace(/[<>:"/\\|?*]/g, '-').trim() || 'polyvoice-video.mp4';
}

export const ExportModal: React.FC<ExportModalProps> = ({
  isOpen,
  onClose,
  audioLangName,
  subtitleLangName,
  videoUrl,
  fileName,
}) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/40 backdrop-blur-xs">
      <div className="relative w-full max-w-md rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 shadow-xl">
        <button
          type="button"
          onClick={onClose}
          className="absolute top-4 right-4 p-1.5 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          aria-label="Đóng"
        >
          <X className="w-4 h-4" />
        </button>

        <div className="space-y-5">
          <div>
            <h3 className="text-lg font-bold text-slate-900 dark:text-slate-100">
              Tải video hiện tại
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              Tải file MP4 thật đã được backend tạo cho ngôn ngữ thuyết minh đang chọn.
            </p>
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-800">
              <div className="flex items-center gap-2">
                <Volume2 className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
                <span className="text-xs font-bold text-slate-600 dark:text-slate-400">Giọng thuyết minh:</span>
              </div>
              <span className="text-xs font-extrabold text-indigo-600 dark:text-indigo-400">{audioLangName}</span>
            </div>
            <div className="flex items-center justify-between p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-800">
              <div className="flex items-center gap-2">
                <Captions className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
                <span className="text-xs font-bold text-slate-600 dark:text-slate-400">Phụ đề player:</span>
              </div>
              <span className="text-xs font-extrabold text-indigo-600 dark:text-indigo-400">{subtitleLangName}</span>
            </div>
          </div>

          <p className="text-[11px] leading-relaxed text-slate-500 dark:text-slate-400">
            Phụ đề được phát độc lập dưới dạng WebVTT và không được burn vào file MP4 tải xuống.
          </p>

          <a
            href={videoUrl}
            download={safeDownloadName(fileName)}
            onClick={onClose}
            className="inline-flex w-full items-center justify-center gap-2 rounded-2xl bg-indigo-600 px-6 py-3 text-sm font-extrabold text-white shadow-md shadow-indigo-500/20 transition-colors hover:bg-indigo-700"
          >
            <Download className="w-4 h-4" />
            Tải Video (.MP4)
          </a>
        </div>
      </div>
    </div>
  );
};
