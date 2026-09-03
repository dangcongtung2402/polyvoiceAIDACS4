import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import TranscriptSegmentModel, TranslatedSegment


class TranscriptRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def replace_transcript(
        self,
        video_id: uuid.UUID,
        segments: list[TranscriptSegmentModel],
    ) -> list[TranscriptSegmentModel]:
        self.db.execute(
            delete(TranscriptSegmentModel).where(
                TranscriptSegmentModel.video_id == video_id
            )
        )
        self.db.add_all(segments)
        self.db.flush()
        return segments

    def list_transcript(self, video_id: uuid.UUID) -> list[TranscriptSegmentModel]:
        return list(
            self.db.scalars(
                select(TranscriptSegmentModel)
                .where(TranscriptSegmentModel.video_id == video_id)
                .order_by(TranscriptSegmentModel.segment_index)
            )
        )

    def add_translation(self, translation: TranslatedSegment) -> None:
        self.db.add(translation)
