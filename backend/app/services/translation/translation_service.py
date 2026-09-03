from app.services.translation.base import TranslationProvider


class TranslationService:
    def __init__(self, provider: TranslationProvider) -> None:
        self._provider = provider

    async def translate(
        self,
        text: str,
        source_language: str,
        target_language: str,
    ) -> str:
        if not source_language.strip() or not target_language.strip():
            raise ValueError("Source and target languages are required")
        return await self._provider.translate(
            text=text,
            source_language=source_language,
            target_language=target_language,
        )

    async def translate_segments(
        self,
        segments: list[dict],
        source_language: str,
        target_language: str,
    ) -> list[dict]:
        translated_texts = await self.translate_batch(
            [segment["text"] for segment in segments],
            source_language,
            target_language,
        )
        return [
            {
                **segment,
                "segment_index": index,
                "translated_text": translated_text,
                "target_language": target_language,
            }
            for index, (segment, translated_text) in enumerate(
                zip(segments, translated_texts, strict=True), start=1
            )
        ]

    async def translate_batch(
        self,
        texts: list[str],
        source_language: str,
        target_language: str,
    ) -> list[str]:
        if not source_language.strip() or not target_language.strip():
            raise ValueError("Source and target languages are required")
        if not texts:
            return []
        return await self._provider.translate_batch(
            texts=texts,
            source_language=source_language,
            target_language=target_language,
        )
