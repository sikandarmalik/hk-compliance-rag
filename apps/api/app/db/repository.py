import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Document, DocumentStatus


class DocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        s3_key: str,
        issuer: str,
        title: str,
        language: str,
        checksum: str,
        doc_id: uuid.UUID | None = None,
    ) -> Document:
        document = Document(
            id=doc_id or uuid.uuid4(),
            s3_key=s3_key,
            issuer=issuer.upper(),
            title=title,
            language=language,
            checksum=checksum,
            status=DocumentStatus.PENDING,
        )
        self.session.add(document)
        await self.session.commit()
        await self.session.refresh(document)
        return document

    async def get_by_id(self, document_id: uuid.UUID) -> Document | None:
        result = await self.session.execute(select(Document).where(Document.id == document_id))
        return result.scalar_one_or_none()

    async def get_by_s3_key(self, s3_key: str) -> Document | None:
        result = await self.session.execute(select(Document).where(Document.s3_key == s3_key))
        return result.scalar_one_or_none()

    async def list_documents(
        self,
        *,
        issuer: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Document], int]:
        query = select(Document)
        count_query = select(func.count()).select_from(Document)

        if issuer:
            issuer_upper = issuer.upper()
            query = query.where(Document.issuer == issuer_upper)
            count_query = count_query.where(Document.issuer == issuer_upper)

        query = query.order_by(Document.created_at.desc()).limit(limit).offset(offset)

        items_result = await self.session.execute(query)
        count_result = await self.session.execute(count_query)

        return list(items_result.scalars().all()), int(count_result.scalar_one())
