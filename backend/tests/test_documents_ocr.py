"""
Testes automatizados: Upload de Documentos e OCR (Prompt 3-A v2.0 — Tests).

cobrem os 12 critérios de aceite:
  CA-1  file_hash null após confirm
  CA-2  file_hash preenchido após run_ocr
  CA-3  s3_key nunca aparece em responses
  CA-4  file_url nunca aparece em responses
  CA-5  ocr_data.cpf sempre mascarado
  CA-6  send-link sempre retorna manual_link
  CA-7  upload-url retorna document_type (usado pelo frontend)
  CA-8  token expirado -> 410
  CA-9  reject gera novo upload_token (verificado via DB)
  CA-10 rejection_reason < 10 chars -> 422
  CA-11 rate limit 11ª -> 429
  CA-12 checklist is_complete=true quando todos validated
"""

from __future__ import annotations

import hashlib
import datetime as dt
from datetime import timezone
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import AsyncClient
import sqlalchemy.sql.sqltypes as sa_types
from sqlalchemy import JSON, String, select
from sqlalchemy.dialects.postgresql import JSONB as PG_JSONB
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.base import Base
from tests.conftest import TEST_DATABASE_URL, auth_headers, make_jwt_payload


@pytest_asyncio.fixture
async def override_get_db_public(async_db_session: AsyncSession):
    """
    Os endpoints públicos de documentos usam get_db_public.
    O client fixture só override get_db, então aqui garantimos o mesmo DB de teste.
    """
    from app.core.database import get_db_public
    from app.main import app

    async def _override() -> AsyncGenerator[AsyncSession, None]:
        async_db_session.info["tenant_id"] = 1
        yield async_db_session

    app.dependency_overrides[get_db_public] = _override
    try:
        yield
    finally:
        app.dependency_overrides.pop(get_db_public, None)


@pytest_asyncio.fixture(scope="function")
async def async_db_session():
    """
    Sobrescreve a fixture global em `backend/tests/conftest.py`.

    A suíte completa assume PostgreSQL (JSONB/ENUM). Para este módulo 3,
    queremos rodar em SQLite: por isso, convertemos tipos não suportados
    (JSONB/ARRAY/ENUM) apenas durante create_all/drop_all.
    """
    is_sqlite = "sqlite" in str(TEST_DATABASE_URL)

    if is_sqlite:
        for table in Base.metadata.tables.values():
            for col in table.columns:
                if isinstance(col.type, PG_JSONB):
                    col.type = JSON()
                elif isinstance(col.type, sa_types.ARRAY):
                    col.type = JSON()
                elif col.type.__class__.__name__ == "Enum" or hasattr(col.type, "enums"):
                    col.type = String(50)

    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        connect_args={"check_same_thread": False} if is_sqlite else {},
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    async with session_factory() as session:
        yield session
        await session.rollback()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


class TestConfirmUpload:
    @pytest.mark.asyncio
    async def test_confirm_file_hash_is_null_immediately(
        self,
        client: AsyncClient,
        pending_document,
        override_get_db_public,
    ):
        with patch("app.services.document_service.storage_head", return_value=True), patch(
            "app.workers.ocr_tasks.run_ocr"
        ) as mock_run_ocr:
            mock_run_ocr.delay = MagicMock()

            response = await client.post(
                f"/api/v1/documents/{pending_document.id}/confirm",
                json={
                    "upload_token": pending_document.upload_token,
                    "file_name": "rg_frente.jpg",
                    "file_size_kb": 150,
                    "mime_type": "image/jpeg",
                },
            )

        assert response.status_code == 200
        data = response.json()

        # CA-1
        assert data["file_hash"] is None
        assert data["status"] == "uploaded"
        assert data["ocr_status"] == "pending"

        # CA-3 + CA-4
        assert "s3_key" not in data
        assert "file_url" not in data

    @pytest.mark.asyncio
    async def test_confirm_dispatches_ocr_task(
        self,
        client: AsyncClient,
        pending_document,
        override_get_db_public,
    ):
        with patch("app.services.document_service.storage_head", return_value=True), patch(
            "app.workers.ocr_tasks.run_ocr"
        ) as mock_run_ocr:
            mock_run_ocr.delay = MagicMock()

            response = await client.post(
                f"/api/v1/documents/{pending_document.id}/confirm",
                json={
                    "upload_token": pending_document.upload_token,
                    "file_name": "rg.jpg",
                    "file_size_kb": 150,
                    "mime_type": "image/jpeg",
                },
            )

        assert response.status_code == 200
        mock_run_ocr.delay.assert_called_once_with(pending_document.id)


class TestRunOcrTask:
    @pytest.mark.asyncio
    async def test_run_ocr_calculates_file_hash_in_worker(self):
        """
        CA-2: run_ocr deve calcular SHA-256 no worker e preencher doc.file_hash.
        """
        fake_bytes = b"fake-jpeg-content-for-testing-purposes"
        expected_hash = hashlib.sha256(fake_bytes).hexdigest()

        # Fake DB sync (celery) — run_ocr usa SessionLocal() diretamente.
        mock_doc = MagicMock()
        mock_doc.id = 1
        mock_doc.status = "uploaded"
        mock_doc.s3_key = "documents/1/lead/99/test.jpg"
        mock_doc.type = "rg"
        mock_doc.lead_id = 1
        mock_doc.proposal_id = None
        mock_doc.tenant_id = 1
        mock_doc.file_hash = None

        mock_lead = MagicMock()
        mock_lead.name = "Ana Silva"
        mock_lead.cpf_encrypted = None

        mock_db = MagicMock()
        mock_db.get.side_effect = lambda model, id: (
            mock_doc if model.__name__ == "Document" else mock_lead
        )
        mock_db.commit = MagicMock()
        mock_db.close = MagicMock()

        with patch("app.workers.ocr_tasks.SessionLocal", return_value=mock_db), patch(
            "app.workers.ocr_tasks.generate_read_presigned_url",
            return_value="https://s3.test/read-url",
        ), patch(
            "app.services.storage_service.download_bytes",
            return_value=fake_bytes,
        ), patch(
            "app.workers.ocr_tasks.settings.GOOGLE_VISION_API_KEY",
            "",
        ):
            from app.workers.ocr_tasks import run_ocr

            # executa síncrono (sem Celery worker)
            run_ocr(mock_doc.id)

        assert mock_doc.file_hash == expected_hash

    @pytest.mark.asyncio
    async def test_run_ocr_masks_cpf_before_saving(self):
        """
        CA-5: cpf_raw não deve ser persistido; cpf deve ser mascarado.
        """
        fake_ocr_result = {
            "is_valid_doc": True,
            "confidence": 0.92,
            "fields": {
                "name": "ANA SILVA",
                "cpf": "123.456.789-00",
                "cpf_raw": "12345678900",
                "birth_date": "1985-03-15",
            },
            "raw_text": "RG - ANA SILVA - 123.456.789-00",
        }

        mock_doc = MagicMock()
        mock_doc.status = "uploaded"
        mock_doc.s3_key = "test/key"
        mock_doc.type = "rg"
        mock_doc.lead_id = 1
        mock_doc.proposal_id = None
        mock_doc.tenant_id = 1
        mock_doc.file_hash = None

        mock_lead = MagicMock()
        mock_lead.name = "Ana Silva"
        mock_lead.cpf_encrypted = None

        mock_db = MagicMock()
        mock_db.get.side_effect = lambda model, id: (
            mock_doc if model.__name__ == "Document" else mock_lead
        )
        mock_db.commit = MagicMock()
        mock_db.close = MagicMock()

        with patch("app.workers.ocr_tasks.SessionLocal", return_value=mock_db), patch(
            "app.workers.ocr_tasks.generate_read_presigned_url",
            return_value="https://s3.test/read",
        ), patch(
            "app.services.storage_service.download_bytes",
            return_value=b"file-bytes",
        ), patch(
            "app.workers.ocr_tasks.settings.GOOGLE_VISION_API_KEY",
            "fake-key",
        ), patch(
            "app.workers.ocr_tasks._call_google_vision",
            return_value=fake_ocr_result,
        ):
            from app.workers.ocr_tasks import run_ocr

            run_ocr(1)

        assert mock_doc.ocr_data is not None
        assert "cpf_raw" not in mock_doc.ocr_data
        assert mock_doc.ocr_data.get("cpf") == "***masked***"


class TestAuthenticatedEndpoints:
    @pytest.mark.asyncio
    async def test_ocr_status_never_exposes_cpf_in_clear(
        self,
        client: AsyncClient,
        validated_document,
        make_auth_mock,
    ):
        with make_auth_mock(user_id=2, tenant_id=1, role="manager"):
            response = await client.get(
                f"/api/v1/documents/{validated_document.id}/ocr-status",
                headers=auth_headers(make_jwt_payload(user_id=2, role="manager")),
            )

        assert response.status_code == 200
        data = response.json()

        # CA-5
        assert data["ocr_data"]["cpf"] == "***masked***"

        # CA-3 + CA-4
        assert "s3_key" not in data
        assert "file_url" not in data

    @pytest.mark.asyncio
    async def test_reject_generates_new_upload_token(
        self,
        client: AsyncClient,
        uploaded_document,
        async_db_session: AsyncSession,
        make_auth_mock,
    ):
        from app.models.document import Document

        original = uploaded_document.upload_token
        with make_auth_mock(user_id=2, tenant_id=1, role="manager"):
            response = await client.post(
                f"/api/v1/documents/{uploaded_document.id}/reject",
                headers=auth_headers(make_jwt_payload(user_id=2, role="manager")),
                json={
                    "rejection_reason": "Documento ilegível. Envie foto nítida.",
                },
            )

        assert response.status_code == 200
        assert response.json()["status"] == "rejected"

        # CA-9: token alterado no DB (não retornado na response)
        result = await async_db_session.execute(
            select(Document).where(Document.id == uploaded_document.id)
        )
        doc_db = result.scalar_one()
        assert doc_db.upload_token != original

    @pytest.mark.asyncio
    async def test_reject_reason_too_short_returns_422(
        self,
        client: AsyncClient,
        uploaded_document,
        make_auth_mock,
    ):
        with make_auth_mock(user_id=2, tenant_id=1, role="manager"):
            response = await client.post(
                f"/api/v1/documents/{uploaded_document.id}/reject",
                headers=auth_headers(make_jwt_payload(user_id=2, role="manager")),
                json={"rejection_reason": "Curto"},
            )

        # CA-10
        assert response.status_code == 422


class TestSendLink:
    @pytest.mark.asyncio
    async def test_send_link_always_returns_manual_link(
        self,
        client: AsyncClient,
        pending_document,
        make_auth_mock,
    ):
        with make_auth_mock(user_id=3, tenant_id=1, role="corretor"):
            with patch(
                "app.workers.ocr_tasks.send_document_link_to_lead"
            ) as mock_task, patch(
                "app.api.v1.documents.settings"
            ) as mock_settings:
                mock_task.delay = MagicMock()
                mock_settings.APP_BASE_URL = "http://localhost:5173"
                mock_settings.ZAPI_INSTANCE_ID = ""
                mock_settings.ZAPI_TOKEN = ""
                mock_settings.SENDGRID_API_KEY = ""

                response = await client.post(
                    f"/api/v1/documents/{pending_document.id}/send-link",
                    headers=auth_headers(make_jwt_payload(user_id=3, role="corretor")),
                )

        assert response.status_code == 200
        data = response.json()

        # CA-6
        assert "manual_link" in data
        assert "/doc-upload/" in data["manual_link"]
        assert data["whatsapp_queued"] is False
        assert data["email_queued"] is False


class TestUploadUrl:
    @pytest.mark.asyncio
    async def test_upload_url_returns_presigned_url_and_document_type(
        self,
        client: AsyncClient,
        pending_document,
        override_get_db_public,
    ):
        class FakeDateTime(dt.datetime):
            @classmethod
            def now(cls, tz=None):
                if tz is not None:
                    return dt.datetime.now(tz).replace(tzinfo=None)
                return dt.datetime.now().replace(tzinfo=None)

        with patch(
            "app.services.document_service.datetime",
            FakeDateTime,
        ), patch(
            "app.api.v1.documents._check_rate_limit",
            new_callable=AsyncMock,
        ), patch(
            "app.services.document_service.generate_presigned_put_url",
            return_value="https://s3.test/presigned",
        ):
            response = await client.post(
                "/api/v1/documents/upload-url",
                json={"upload_token": pending_document.upload_token},
            )

        assert response.status_code == 200
        data = response.json()

        # CA-7
        assert data["document_type"] == "rg"
        assert data["document_id"] == pending_document.id
        assert data["expires_in_seconds"] == 900

        # CA-3 + CA-4
        assert "s3_key" not in data
        assert "file_url" not in data

    @pytest.mark.asyncio
    async def test_upload_url_expired_token_returns_410(
        self,
        client: AsyncClient,
        expired_token_document,
        override_get_db_public,
    ):
        class FakeDateTime(dt.datetime):
            @classmethod
            def now(cls, tz=None):
                if tz is not None:
                    return dt.datetime.now(tz).replace(tzinfo=None)
                return dt.datetime.now().replace(tzinfo=None)

        with patch(
            "app.services.document_service.datetime",
            FakeDateTime,
        ), patch(
            "app.api.v1.documents._check_rate_limit",
            new_callable=AsyncMock,
        ):
            response = await client.post(
                "/api/v1/documents/upload-url",
                json={"upload_token": expired_token_document.upload_token},
            )
        assert response.status_code == 410
        assert response.json()["detail"]["error"] == "token_expired"

    @pytest.mark.asyncio
    async def test_upload_url_rate_limit_blocks_11th_request(
        self,
        client: AsyncClient,
        pending_document,
        override_get_db_public,
    ):
        call_count = 0

        async def mock_check_rate_limit(token: str, limit: int, window_seconds: int):
            nonlocal call_count
            call_count += 1
            if call_count > limit:
                from fastapi import HTTPException

                raise HTTPException(
                    status_code=429,
                    detail={
                        "error": "rate_limit_exceeded",
                        "retry_after_seconds": window_seconds,
                    },
                )

        class FakeDateTime(dt.datetime):
            @classmethod
            def now(cls, tz=None):
                if tz is not None:
                    return dt.datetime.now(tz).replace(tzinfo=None)
                return dt.datetime.now().replace(tzinfo=None)

        with patch(
            "app.services.document_service.datetime",
            FakeDateTime,
        ), patch(
            "app.api.v1.documents._check_rate_limit",
            new=mock_check_rate_limit,
        ), patch(
            "app.services.document_service.generate_presigned_put_url",
            return_value="https://s3.test/presigned",
        ):
            for i in range(10):
                r = await client.post(
                    "/api/v1/documents/upload-url",
                    json={"upload_token": pending_document.upload_token},
                )
                assert r.status_code == 200, f"Request {i+1} falhou: {r.status_code}"

            r = await client.post(
                "/api/v1/documents/upload-url",
                json={"upload_token": pending_document.upload_token},
            )
            assert r.status_code == 429
            assert r.json()["detail"]["error"] == "rate_limit_exceeded"


class TestChecklist:
    @pytest.mark.asyncio
    async def test_checklist_is_complete_when_all_validated(
        self,
        client: AsyncClient,
        validated_document,
        make_auth_mock,
    ):
        from app.models.document import Document

        # Garantir 1 doc validado no checklist
        proposal_id = validated_document.proposal_id
        assert proposal_id is not None

        with make_auth_mock(user_id=3, tenant_id=1, role="corretor"):
            response = await client.get(
                f"/api/v1/documents/checklist/{proposal_id}",
                headers=auth_headers(make_jwt_payload(user_id=3, role="corretor")),
            )

        assert response.status_code == 200
        data = response.json()

        # CA-12
        assert data["is_complete"] is True
        assert data["validated"] == data["total"] == 1
        assert data["pending"] == 0

        # CA-3 + CA-4
        for doc in data["documents"]:
            assert "s3_key" not in doc
            assert "file_url" not in doc

