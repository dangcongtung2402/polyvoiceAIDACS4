import unittest

from app.ai.service import AIService, TranscriptContextSegment


class StubProvider:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    async def complete_json(self, *, system, prompt):
        self.requests.append((system, prompt))
        return self.responses.pop(0)


class AIServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_long_correction_is_batched_without_losing_segment_ids(self):
        provider = StubProvider([
            {'segments': [{'segment_id': 1, 'text': 'Corrected one'}]},
            {'segments': [{'segment_id': 2, 'text': 'Corrected two'}]},
        ])
        service = AIService(provider, max_context_chars=128)
        result = await service.correct([
            TranscriptContextSegment(1, 0, 1, 'a' * 70),
            TranscriptContextSegment(2, 1, 2, 'b' * 70),
        ])
        self.assertEqual(result, {1: 'Corrected one', 2: 'Corrected two'})
        self.assertEqual(len(provider.requests), 2)
    async def test_summary_uses_timestamped_transcript_and_structured_output(self):
        provider = StubProvider([
            {
                "summary": "A lesson about studying in Japan.",
                "topics": ["Study", "Japan"],
                "keywords": ["school", "Japan"],
            }
        ])
        service = AIService(provider)
        result = await service.summarize([
            TranscriptContextSegment(1, 12.5, 15.2, "I study in Japan."),
        ])

        self.assertEqual(result.summary, "A lesson about studying in Japan.")
        self.assertEqual(result.topics, ["Study", "Japan"])
        self.assertIn("[1] 00:12.500-00:15.200", provider.requests[0][1])

    async def test_question_answer_rejects_provider_citations_outside_transcript(self):
        provider = StubProvider([
            {"answer": "Unsupported answer", "segment_ids": [99]}
        ])
        service = AIService(provider)

        with self.assertRaisesRegex(ValueError, "invalid transcript citations"):
            await service.answer(
                [TranscriptContextSegment(1, 3.0, 5.0, "Real content")],
                "What happened?",
            )

    async def test_question_answer_returns_valid_timestamped_evidence(self):
        provider = StubProvider([
            {"answer": "The speaker studies in Japan.", "segment_ids": [2]}
        ])
        service = AIService(provider)
        result = await service.answer(
            [
                TranscriptContextSegment(1, 0.0, 2.0, "Introduction"),
                TranscriptContextSegment(2, 8.25, 11.0, "I study in Japan."),
            ],
            "Where does the speaker study?",
        )

        self.assertEqual(result.answer, "The speaker studies in Japan.")
        self.assertEqual(result.evidence[0].segment_id, 2)
        self.assertEqual(result.evidence[0].start_time, 8.25)

    async def test_correction_preserves_ids_and_rejects_missing_segments(self):
        provider = StubProvider([
            {"segments": [{"segment_id": 1, "text": "Hello, world!"}]},
            {"segments": []},
        ])
        service = AIService(provider)
        segments = [TranscriptContextSegment(1, 0.0, 1.0, "hello world")]

        corrected = await service.correct(segments)
        self.assertEqual(corrected, {1: "Hello, world!"})
        with self.assertRaisesRegex(ValueError, "exactly once"):
            await service.correct(segments)

    async def test_empty_transcript_and_question_are_rejected_without_provider_call(self):
        provider = StubProvider([])
        service = AIService(provider)

        with self.assertRaisesRegex(ValueError, "transcript"):
            await service.summarize([])
        with self.assertRaisesRegex(ValueError, "Question"):
            await service.answer(
                [TranscriptContextSegment(1, 0.0, 1.0, "Hello")], "   "
            )
        self.assertEqual(provider.requests, [])

