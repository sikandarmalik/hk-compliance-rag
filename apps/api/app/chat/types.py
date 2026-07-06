import uuid
from dataclasses import dataclass, field


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    chunk_index: int
    content: str
    metadata: dict = field(default_factory=dict)
    distance: float = 0.0
    reranker_score: float | None = None

    @property
    def score(self) -> float:
        if self.reranker_score is not None:
            return self.reranker_score
        return max(0.0, 1.0 - self.distance)
