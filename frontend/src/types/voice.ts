export interface Voice {
  id: string;
  language_code: string;
  locale: string;
  display_name: string;
  gender: string;
  provider: 'azure-speech';
  recommended: boolean;
}

export interface TargetVoiceSetting {
  voiceId: string;
  speechRate: number;
}
