from azure.ai.translation.text import TextTranslationClient
from azure.core.credentials import AzureKeyCredential
from azure.core.exceptions import (
    AzureError,
    HttpResponseError,
    ServiceRequestError,
    ServiceResponseError,
)

from app.core.config import Settings
from app.core.exceptions import ServiceConfigurationError, TranslationProviderError
from app.services.translation.base import TranslationProvider
from app.utils.retry import run_sync_with_retry


def _is_transient_azure_error(error: Exception) -> bool:
    if isinstance(error, (ServiceRequestError, ServiceResponseError, TimeoutError)):
        return True
    if isinstance(error, HttpResponseError):
        response = getattr(error, "response", None)
        status_code = getattr(error, "status_code", None) or getattr(
            response, "status_code", None
        )
        return status_code == 429 or (status_code is not None and status_code >= 500)
    return False


class AzureTranslatorProvider(TranslationProvider):
    # Keep a safety margin below Azure Translator's 1,000 item / 50,000
    # character request limits while allowing a typical video to translate
    # all of its segments in one network round trip.
    _MAX_BATCH_ITEMS = 500
    _MAX_BATCH_CHARACTERS = 45_000

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: TextTranslationClient | None = None

    def _get_client(self) -> TextTranslationClient:
        if not self._settings.azure_translator_configured:
            raise ServiceConfigurationError(
                "Azure Translator service is not configured. Missing: "
                + ", ".join(
                    self._settings.missing_azure_translator_variables()
                )
            )
        if self._client is None:
            self._client = TextTranslationClient(
                endpoint=self._settings.AZURE_TRANSLATOR_ENDPOINT,
                # requirements pins SDK 1.0.1, whose public client selects v3.
                # That release cannot accept api_version explicitly (duplicate
                # constructor argument upstream). Wire tests guard the version.
                credential=AzureKeyCredential(
                    self._settings.AZURE_TRANSLATOR_KEY
                ),
                region=self._settings.AZURE_TRANSLATOR_REGION,
            )
        return self._client

    async def translate(
        self,
        text: str,
        source_language: str,
        target_language: str,
    ) -> str:
        result = await self.translate_batch(
            [text], source_language, target_language
        )
        return result[0]

    @classmethod
    def _batches(cls, items: list[tuple[int, str]]) -> list[list[tuple[int, str]]]:
        batches: list[list[tuple[int, str]]] = []
        current: list[tuple[int, str]] = []
        character_count = 0
        for item in items:
            text_length = len(item[1])
            if current and (
                len(current) >= cls._MAX_BATCH_ITEMS
                or character_count + text_length > cls._MAX_BATCH_CHARACTERS
            ):
                batches.append(current)
                current = []
                character_count = 0
            current.append(item)
            character_count += text_length
        if current:
            batches.append(current)
        return batches

    async def translate_batch(
        self,
        texts: list[str],
        source_language: str,
        target_language: str,
    ) -> list[str]:
        if not texts:
            return []
        translated = [""] * len(texts)
        nonempty = [(index, text) for index, text in enumerate(texts) if text.strip()]
        if not nonempty:
            return translated
        client = self._get_client()

        for batch in self._batches(nonempty):
            batch_texts = [text for _, text in batch]

            def request() -> list[str]:
                result = client.translate(
                    body=batch_texts,
                    from_language=source_language,
                    to_language=[target_language],
                    # One retry owner: SDK retries otherwise multiply the outer
                    # retry budget for 503/timeouts and can stall the pipeline.
                    retry_total=0,
                    connection_timeout=self._settings.AZURE_TRANSLATOR_CONNECTION_TIMEOUT_SECONDS,
                    read_timeout=self._settings.AZURE_TRANSLATOR_READ_TIMEOUT_SECONDS,
                )
                if not result or len(result) != len(batch):
                    raise TranslationProviderError(
                        "Azure Translator returned an incomplete translation batch"
                    )
                output: list[str] = []
                for item in result:
                    if not item.translations:
                        raise TranslationProviderError(
                            "Azure Translator returned no translation"
                        )
                    output.append(item.translations[0].text)
                return output

            try:
                batch_results = await run_sync_with_retry(
                    request,
                    should_retry=_is_transient_azure_error,
                    max_retries=self._settings.AZURE_MAX_RETRIES,
                    base_delay_seconds=self._settings.AZURE_RETRY_BASE_SECONDS,
                    operation_name="azure_translation_batch",
                )
            except ServiceConfigurationError:
                raise
            except TranslationProviderError:
                raise
            except AzureError as error:
                status = getattr(error, 'status_code', None)
                status_label = f" HTTP {status}" if status is not None else ""
                raise TranslationProviderError(
                    f"Azure Translator{status_label} request failed: {str(error)[:1000]}"
                ) from error

            for (original_index, _), translated_text in zip(
                batch, batch_results, strict=True
            ):
                translated[original_index] = translated_text
        return translated
