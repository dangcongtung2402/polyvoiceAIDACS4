from app.core.language_config import normalize_language


PREVIEW_SENTENCES: dict[str, str] = {
    "vi": "Chào mừng bạn đến với PolyVoice AI.",
    "en": "Welcome to PolyVoice AI.",
    "ja": "PolyVoice AIへようこそ。",
    "ko": "PolyVoice AI에 오신 것을 환영합니다.",
    "fr": "Bienvenue sur PolyVoice AI.",
    "de": "Willkommen bei PolyVoice AI.",
    "zh-Hans": "欢迎使用 PolyVoice AI。",
    "zh-Hant": "歡迎使用 PolyVoice AI。",
    "es": "Te damos la bienvenida a PolyVoice AI.",
    "pt": "Bem-vindo ao PolyVoice AI.",
    "it": "Benvenuto su PolyVoice AI.",
    "th": "ยินดีต้อนรับสู่ PolyVoice AI",
    "ru": "Добро пожаловать в PolyVoice AI.",
    "id": "Selamat datang di PolyVoice AI.",
    "ms": "Selamat datang ke PolyVoice AI.",
    "fil": "Maligayang pagdating sa PolyVoice AI.",
    "ar": "مرحبًا بك في PolyVoice AI.",
    "hi": "PolyVoice AI में आपका स्वागत है।",
    "nl": "Welkom bij PolyVoice AI.",
    "tr": "PolyVoice AI'a hoş geldiniz.",
}

DEFAULT_PREVIEW_SENTENCE = "Welcome to PolyVoice AI."

RECOMMENDED_VOICE_IDS: dict[str, str] = {
    "vi": "vi-VN-HoaiMyNeural",
    "en": "en-US-AvaMultilingualNeural",
    "ja": "ja-JP-NanamiNeural",
    "fr": "fr-FR-DeniseNeural",
    "de": "de-DE-KatjaNeural",
    "ko": "ko-KR-SunHiNeural",
    "zh-Hans": "zh-CN-XiaoxiaoNeural",
    "zh-Hant": "zh-TW-HsiaoChenNeural",
    "ru": "ru-RU-SvetlanaNeural",
    "es": "es-ES-ElviraNeural",
    "pt": "pt-PT-RaquelNeural",
    "it": "it-IT-ElsaNeural",
    "th": "th-TH-PremwadeeNeural",
    "id": "id-ID-GadisNeural",
    "ms": "ms-MY-YasminNeural",
    "fil": "fil-PH-BlessicaNeural",
    "ar": "ar-SA-ZariyahNeural",
    "hi": "hi-IN-SwaraNeural",
    "nl": "nl-NL-ColetteNeural",
    "tr": "tr-TR-EmelNeural",
}


def preview_sentence(language_code: str) -> str:
    try:
        normalized = normalize_language(language_code)
    except ValueError:
        return DEFAULT_PREVIEW_SENTENCE
    return PREVIEW_SENTENCES.get(normalized, DEFAULT_PREVIEW_SENTENCE)
