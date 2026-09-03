class ServiceConfigurationError(RuntimeError):
    """Raised when an external provider has not been configured."""


class MediaProcessingError(RuntimeError):
    """Raised when a local FFmpeg/ffprobe command fails."""


class ProviderError(RuntimeError):
    """Raised when a configured cloud provider cannot complete a request."""


class TranslationProviderError(ProviderError):
    """Raised when Azure Translator cannot complete a translation."""


class SpeechProviderError(ProviderError):
    """Raised when Azure Speech cannot list voices or synthesize audio."""


class TranscriptionError(RuntimeError):
    """Raised when local faster-whisper transcription fails."""
