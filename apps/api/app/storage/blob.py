from datetime import UTC, datetime, timedelta
from functools import lru_cache

from azure.core.exceptions import AzureError, ResourceNotFoundError
from azure.storage.blob import (
    BlobSasPermissions,
    BlobServiceClient,
    ContentSettings,
    generate_blob_sas,
)

from app.config import settings
from app.storage.paths import (
    build_processed_blob_key,
    build_raw_blob_key,
    parse_raw_blob_key,
    sha256_hex,
)

__all__ = [
    "build_processed_blob_key",
    "build_raw_blob_key",
    "check_blob_storage",
    "download_bytes",
    "generate_blob_sas_url",
    "object_exists",
    "parse_raw_blob_key",
    "sha256_hex",
    "upload_bytes",
    "upload_text",
]


@lru_cache
def get_blob_service_client() -> BlobServiceClient:
    if settings.azure_storage_connection_string:
        return BlobServiceClient.from_connection_string(settings.azure_storage_connection_string)

    if settings.azure_storage_account_name and settings.azure_storage_account_key:
        account_url = settings.azure_blob_endpoint or (
            f"https://{settings.azure_storage_account_name}.blob.core.windows.net"
        )
        return BlobServiceClient(
            account_url=account_url,
            credential=settings.azure_storage_account_key,
        )

    raise ValueError("azure_blob_storage_not_configured")


def _container_client():
    client = get_blob_service_client().get_container_client(settings.azure_blob_container)
    if not client.exists():
        client.create_container()
    return client


def upload_bytes(*, key: str, data: bytes, content_type: str = "application/pdf") -> None:
    blob_client = _container_client().get_blob_client(key)
    blob_client.upload_blob(
        data,
        overwrite=True,
        content_settings=ContentSettings(content_type=content_type),
    )


def upload_text(*, key: str, text: str, content_type: str = "application/json") -> None:
    upload_bytes(key=key, data=text.encode("utf-8"), content_type=content_type)


def download_bytes(*, key: str) -> bytes:
    blob_client = _container_client().get_blob_client(key)
    return blob_client.download_blob().readall()


def object_exists(key: str) -> bool:
    blob_client = _container_client().get_blob_client(key)
    return blob_client.exists()


def generate_blob_sas_url(*, key: str, expiry_seconds: int | None = None) -> str:
    expiry = expiry_seconds or settings.azure_sas_expiry_seconds
    account_name = settings.azure_storage_account_name
    account_key = settings.azure_storage_account_key

    if not account_name or not account_key:
        raise ValueError("azure_blob_sas_requires_account_name_and_key")

    sas_token = generate_blob_sas(
        account_name=account_name,
        container_name=settings.azure_blob_container,
        blob_name=key,
        account_key=account_key,
        permission=BlobSasPermissions(read=True),
        expiry=datetime.now(UTC) + timedelta(seconds=expiry),
    )

    base_url = settings.azure_blob_public_endpoint or settings.azure_blob_endpoint
    if not base_url:
        base_url = f"https://{account_name}.blob.core.windows.net"

    return f"{base_url.rstrip('/')}/{settings.azure_blob_container}/{key}?{sas_token}"


async def check_blob_storage() -> tuple[bool, str]:
    try:
        container = _container_client()
        container.get_container_properties()
        return True, "ok"
    except ResourceNotFoundError:
        return False, "blob_container_not_found"
    except AzureError as exc:
        return False, f"blob_unavailable:{exc.__class__.__name__}"
    except Exception as exc:  # noqa: BLE001
        return False, f"blob_error:{exc.__class__.__name__}"
