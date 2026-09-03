import type { Language } from '../types/language';

export const AVAILABLE_LANGUAGES: Language[] = [
  { id: 'vi', code: 'vi', name: 'Vietnamese', nativeName: 'Tiếng Việt', flag: '🇻🇳' },
  { id: 'en', code: 'en', name: 'English', nativeName: 'English', flag: '🇺🇸' },
  { id: 'ja', code: 'ja', name: 'Japanese', nativeName: '日本語', flag: '🇯🇵' },
  { id: 'ko', code: 'ko', name: 'Korean', nativeName: '한국어', flag: '🇰🇷' },
  {
    id: 'zh-Hans', code: 'zh-Hans', name: 'Chinese (Simplified)',
    nativeName: '中文（简体）', flag: '🇨🇳',
  },
  {
    id: 'zh-Hant', code: 'zh-Hant', name: 'Chinese (Traditional)',
    nativeName: '中文（繁體）', flag: '🇹🇼',
  },
  { id: 'fr', code: 'fr', name: 'French', nativeName: 'Français', flag: '🇫🇷' },
  { id: 'de', code: 'de', name: 'German', nativeName: 'Deutsch', flag: '🇩🇪' },
  { id: 'es', code: 'es', name: 'Spanish', nativeName: 'Español', flag: '🇪🇸' },
  { id: 'pt', code: 'pt', name: 'Portuguese', nativeName: 'Português', flag: '🇵🇹' },
  { id: 'it', code: 'it', name: 'Italian', nativeName: 'Italiano', flag: '🇮🇹' },
  { id: 'ru', code: 'ru', name: 'Russian', nativeName: 'Русский', flag: '🇷🇺' },
  { id: 'th', code: 'th', name: 'Thai', nativeName: 'ไทย', flag: '🇹🇭' },
  {
    id: 'id', code: 'id', name: 'Indonesian',
    nativeName: 'Bahasa Indonesia', flag: '🇮🇩',
  },
  { id: 'ms', code: 'ms', name: 'Malay', nativeName: 'Bahasa Melayu', flag: '🇲🇾' },
  { id: 'fil', code: 'fil', name: 'Filipino', nativeName: 'Filipino', flag: '🇵🇭' },
  { id: 'ar', code: 'ar', name: 'Arabic', nativeName: 'العربية', flag: '🇸🇦' },
  { id: 'hi', code: 'hi', name: 'Hindi', nativeName: 'हिन्दी', flag: '🇮🇳' },
  { id: 'nl', code: 'nl', name: 'Dutch', nativeName: 'Nederlands', flag: '🇳🇱' },
  { id: 'tr', code: 'tr', name: 'Turkish', nativeName: 'Türkçe', flag: '🇹🇷' },
];

export const ORIGINAL_LANGUAGES: Language[] = [
  {
    id: 'auto', code: 'auto', name: 'Tự động nhận diện',
    nativeName: 'Auto detect', flag: '🌐', isDefault: true,
  },
  ...AVAILABLE_LANGUAGES,
];

const LANGUAGE_ALIASES: Record<string, string> = {
  zh: 'zh-Hans',
  'zh-cn': 'zh-Hans',
  'zh-hans': 'zh-Hans',
  'zh-tw': 'zh-Hant',
  'zh-hant': 'zh-Hant',
  tl: 'fil',
};

export function languageInfo(code: string): Language {
  const normalizedCode = LANGUAGE_ALIASES[code.toLowerCase()] ?? code;
  return (
    AVAILABLE_LANGUAGES.find((language) => language.code === normalizedCode) ?? {
      id: code,
      code,
      name: code.toUpperCase(),
      nativeName: code.toUpperCase(),
      flag: '🌐',
    }
  );
}
