SUPPORTED_LANGUAGE_CODES = frozenset(
    {
        "vi",
        "en",
        "ja",
        "ko",
        "zh-Hans",
        "zh-Hant",
        "fr",
        "de",
        "es",
        "pt",
        "it",
        "ru",
        "th",
        "id",
        "ms",
        "fil",
        "ar",
        "hi",
        "nl",
        "tr",
    }
)

_LANGUAGE_ALIASES = {
    "zh": "zh-Hans",
    "zh-cn": "zh-Hans",
    "zh-hans": "zh-Hans",
    "zh-tw": "zh-Hant",
    "zh-hk": "zh-Hant",
    "zh-hant": "zh-Hant",
    "tl": "fil",
}


def normalize_language(value: str, *, allow_auto: bool = False) -> str:
    key = value.strip().lower()
    if allow_auto and key == "auto":
        return "auto"
    normalized = _LANGUAGE_ALIASES.get(key, key)
    if normalized not in SUPPORTED_LANGUAGE_CODES:
        allowed = SUPPORTED_LANGUAGE_CODES | ({"auto"} if allow_auto else set())
        supported = ", ".join(sorted(allowed))
        raise ValueError(f"Unsupported language '{value}'. Supported: {supported}")
    return normalized


def whisper_language_code(language_code: str) -> str:
    """Map application language codes to faster-whisper language hints."""
    normalized = normalize_language(language_code)
    if normalized in {"zh-Hans", "zh-Hant"}:
        return "zh"
    if normalized == "fil":
        return "tl"
    return normalized


def voice_matches_language(locale: str, language_code: str) -> bool:
    """Match an Azure Speech locale to one canonical target language."""
    normalized = normalize_language(language_code)
    locale_lower = locale.strip().lower()
    if normalized == "zh-Hans":
        return locale_lower == "zh-cn"
    if normalized == "zh-Hant":
        return locale_lower == "zh-tw"
    return locale_lower.startswith(f"{normalized.lower()}-")
