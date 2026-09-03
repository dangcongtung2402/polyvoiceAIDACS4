import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { getProcessingStatus } from '../api/processing';
import { absoluteMediaUrl, ApiError } from '../api/client';
import type { ProcessingApiResponse } from '../types/video';
import type { StepItem } from '../types/language';
import { languageInfo } from '../data/languages';
import { ProcessingStep } from '../components/processing/ProcessingStep';
import { ProgressBar } from '../components/common/ProgressBar';
import { PrimaryButton } from '../components/common/PrimaryButton';
import { Clock, Play, ArrowLeft, CheckCircle2, Sparkles, AlertTriangle } from 'lucide-react';

function formatDuration(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const remainder = Math.floor(seconds % 60);
  return `${minutes.toString().padStart(2, '0')}:${remainder.toString().padStart(2, '0')}`;
}

export const ProcessingPage: React.FC = () => {
  const { id = '' } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [data, setData] = useState<ProcessingApiResponse | null>(null);
  const [error, setError] = useState('');
  const [now, setNow] = useState(0);

  useEffect(() => {
    let active = true;
    let timer: number | undefined;
    const poll = async () => {
      try {
        const response = await getProcessingStatus(id);
        if (!active) return;
        setData(response);
        setNow(Date.now());
        setError('');
        if (!['completed', 'partially_completed', 'failed'].includes(response.status)) {
          timer = window.setTimeout(poll, 2500);
        }
      } catch (requestError) {
        if (!active) return;
        setError(requestError instanceof Error ? requestError.message : 'Không thể tải tiến trình.');
        const retryable = !(requestError instanceof ApiError)
          || requestError.status === 0
          || requestError.status >= 500;
        if (retryable) timer = window.setTimeout(poll, 2500);
      }
    };
    void poll();
    return () => {
      active = false;
      if (timer) window.clearTimeout(timer);
    };
  }, [id]);

  useEffect(() => {
    if (!data || ['completed', 'partially_completed', 'failed'].includes(data.status)) {
      return;
    }
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [data]);

  const steps = useMemo<StepItem[]>(() => {
    if (!data) return [];
    const common = data.common_steps.map((step, index) => ({
      id: index + 1,
      title: step.title,
      status: step.status,
      progress: step.progress,
    }));
    const languages = data.languages.map((language, index) => {
      const info = languageInfo(language.language_code);
      return {
        id: common.length + index + 1,
        title: `${language.current_step ?? 'Xử lý'} · ${info.flag} ${info.name}`,
        status: language.status,
        progress: language.progress,
      };
    });
    return [...common, ...languages];
  }, [data]);

  const terminal = data && ['completed', 'partially_completed', 'failed'].includes(data.status);
  const canOpenResult = data && ['completed', 'partially_completed'].includes(data.status);
  const loadFailed = Boolean(error && !data);
  const activityAgeSeconds = data
    ? Math.max(0, Math.floor((now - new Date(data.updated_at).getTime()) / 1000))
    : 0;

  return (
    <div className="max-w-3xl mx-auto space-y-6 pb-12 animate-fade-in">
      <button
        type="button"
        onClick={() => navigate('/create')}
        className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-500 hover:text-indigo-600 transition-colors"
      >
        <ArrowLeft className="w-3.5 h-3.5" />
        <span>Quay lại trang tạo video</span>
      </button>

      <div className="rounded-3xl bg-white border border-slate-100 p-6 sm:p-8 shadow-sm space-y-6">
        <div className="text-center space-y-1.5 border-b border-slate-100 pb-5">
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-amber-50 border border-amber-100 text-amber-700 text-xs font-bold">
            <Sparkles className="w-3.5 h-3.5" />
            <span>AI Processing Pipeline</span>
          </div>
          <h1 className="text-xl sm:text-2xl font-extrabold text-slate-900">
            {loadFailed
              ? 'Không thể tải tiến trình'
              : terminal
                ? 'Quá trình xử lý đã kết thúc'
                : 'Đang tạo phiên bản đa ngôn ngữ'}
          </h1>
          <p className="text-xs text-slate-500 max-w-md mx-auto">
            Tiến trình được cập nhật trực tiếp từ backend PolyVoice AI.
          </p>
        </div>

        {data && (
          <div className="flex flex-col sm:flex-row items-center gap-4 p-3.5 rounded-2xl bg-slate-50 border border-slate-100">
            {data.thumbnail_url && (
              <img
                src={absoluteMediaUrl(data.thumbnail_url)}
                alt={data.title}
                className="w-full sm:w-32 h-20 object-cover rounded-xl shadow-xs"
              />
            )}
            <div className="flex-1 space-y-1 text-center sm:text-left">
              <h3 className="font-extrabold text-slate-800 text-sm">{data.title}</h3>
              <div className="text-xs font-medium text-slate-500">
                Thời lượng: <strong>{formatDuration(data.duration_seconds)}</strong>
                {' · '}Ngôn ngữ: <strong>{data.detected_language ?? data.source_language}</strong>
              </div>
            </div>
          </div>
        )}

        <div className="space-y-3 p-5 rounded-2xl bg-indigo-50/60 border border-indigo-100">
          <div className="flex items-center justify-between">
            <div className="space-y-0.5">
              <span className="text-[11px] font-extrabold text-indigo-600 uppercase tracking-wider">
                {(data?.status ?? (loadFailed ? 'error' : 'loading')).replace('_', ' ')}
              </span>
              <h4 className="text-xs font-bold text-slate-800">
                {data?.current_step ?? (loadFailed ? 'Không thể tải trạng thái' : 'Đang tải trạng thái...')}
              </h4>
            </div>
            <div className="text-2xl font-black text-indigo-600">{data?.overall_progress ?? 0}%</div>
          </div>
          <ProgressBar progress={data?.overall_progress ?? 0} showLabel={false} size="md" />
          {!terminal && !loadFailed && (
            <div className="flex items-center gap-1.5 text-xs text-slate-500 font-medium">
              <Clock className="w-3.5 h-3.5 text-indigo-500" />
              <span>
                {activityAgeSeconds < 15
                  ? 'Hệ thống đang hoạt động · tự động cập nhật mỗi 2,5 giây.'
                  : `Chưa có bước tiến mới trong ${activityAgeSeconds} giây; hệ thống vẫn đang theo dõi.`}
              </span>
            </div>
          )}
        </div>

        {(error || data?.error_message) && (
          <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs font-semibold text-rose-700">
            <AlertTriangle className="h-4 w-4 flex-shrink-0" />
            <span>{error || data?.error_message}</span>
          </div>
        )}

        {steps.length > 0 && (
          <div className="space-y-3 pt-1">
            <h4 className="text-xs font-extrabold text-slate-800 uppercase tracking-wider">Tiến trình chi tiết</h4>
            <div className="p-4 sm:p-5 rounded-2xl bg-white border border-slate-100">
              {steps.map((step, index) => (
                <ProcessingStep key={step.id} step={step} isLast={index === steps.length - 1} />
              ))}
            </div>
          </div>
        )}

        <div className="pt-3 border-t border-slate-100 flex flex-col sm:flex-row items-center justify-between gap-4">
          {data && (
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0" />
              <span>Backend tiếp tục xử lý khi bạn rời trang này.</span>
            </div>
          )}
          {canOpenResult && (
            <PrimaryButton
              icon={<Play className="w-3.5 h-3.5 fill-current" />}
              onClick={() => navigate(`/video/${id}`)}
            >
              Xem kết quả
            </PrimaryButton>
          )}
        </div>
      </div>
    </div>
  );
};
