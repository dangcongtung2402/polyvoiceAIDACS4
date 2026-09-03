export interface Language {
  id: string;
  code: string;
  name: string;
  nativeName: string;
  flag: string;
  isDefault?: boolean;
}

export type ProcessingStatus =
  | 'uploaded'
  | 'pending'
  | 'queued'
  | 'processing'
  | 'completed'
  | 'partially_completed'
  | 'failed';

export interface StepItem {
  id: number;
  title: string;
  status: ProcessingStatus;
  progress?: number;
}
