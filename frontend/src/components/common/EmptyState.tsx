import React from 'react';
import { Video, Plus } from 'lucide-react';
import { PrimaryButton } from './PrimaryButton';
import { useNavigate } from 'react-router-dom';

interface EmptyStateProps {
  title?: string;
  description?: string;
  actionText?: string;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  title = 'Chưa có video nào',
  description = 'Bạn chưa tạo video đa ngôn ngữ nào. Hãy tải lên video văn hóa - du lịch đầu tiên của bạn!',
  actionText = 'Tạo video mới',
}) => {
  const navigate = useNavigate();

  return (
    <div className="flex flex-col items-center justify-center p-12 text-center rounded-3xl border border-dashed border-slate-300 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/50">
      <div className="w-16 h-16 rounded-2xl bg-indigo-50 dark:bg-indigo-950/60 flex items-center justify-center text-indigo-600 dark:text-indigo-400 mb-4 shadow-xs">
        <Video className="w-8 h-8" />
      </div>
      <h3 className="text-xl font-bold text-slate-800 dark:text-slate-100 mb-2">{title}</h3>
      <p className="text-slate-500 dark:text-slate-400 text-sm max-w-md mb-6">{description}</p>
      <PrimaryButton icon={<Plus className="w-4 h-4" />} onClick={() => navigate('/create')}>
        {actionText}
      </PrimaryButton>
    </div>
  );
};
