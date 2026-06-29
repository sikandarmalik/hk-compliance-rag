import hashlib
from functools import lru_cache

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.config import settings


def build_raw_s3_key(issuer: str, doc_id: str) -> str:
    issuer_slug = issuer.strip().lower()
    doc_slug = doc_id.strip().lower()
    return f"raw/{issuer_slug}/{doc_slug}/source.pdf"


def build_processed_s3_key(issuer: str, doc_id: str, artifact: str) -> str:
    issuer_slug = issuer.strip().lower()
    doc_slug = doc_id.strip().lower()
    return f"processed/{issuer_slug}/{doc_slug}/{artifact}"


def parse_raw_s3_key(s3_key: str) -> tuple[str, str]:
    """Return (issuer_slug, doc_slug) from raw/{issuer}/{doc}/source.pdf."""
    parts = s3_key.split("/")
    if len(parts) < 4 or parts[0] != "raw" or parts[-1] != "source.pdf":
        raise ValueError(f"invalid raw s3_key: {s3_key}")
    return parts[1], parts[2]


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@lru_cache
def _boto_config() -> Config:
    return Config(signature_version="s3v4")


def get_s3_client(*, endpoint_url: str | None = None):
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url or settings.s3_endpoint_url,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
        config=_boto_config(),
    )


def upload_bytes(*, key: str, data: bytes, content_type: str = "application/pdf") -> None:
    client = get_s3_client()
    client.put_object(
        Bucket=settings.s3_bucket,
        Key=key,
        Body=data,
        ContentType=content_type,
    )


def upload_text(*, key: str, text: str, content_type: str = "application/json") -> None:
    upload_bytes(key=key, data=text.encode("utf-8"), content_type=content_type)


def download_bytes(*, key: str) -> bytes:
    client = get_s3_client()
    response = client.get_object(Bucket=settings.s3_bucket, Key=key)
    return response["Body"].read()


def generate_presigned_get_url(*, key: str, expiry_seconds: int | None = None) -> str:
    client = get_s3_client(endpoint_url=settings.s3_public_endpoint_url)
    return client.generate_presigned_url(
        ClientMethod="get_object",
        Params={"Bucket": settings.s3_bucket, "Key": key},
        ExpiresIn=expiry_seconds or settings.s3_presign_expiry_seconds,
    )


def object_exists(key: str) -> bool:
    client = get_s3_client()
    try:
        client.head_object(Bucket=settings.s3_bucket, Key=key)
        return True
    except ClientError:
        return False


async def check_s3() -> tuple[bool, str]:
    try:
        client = get_s3_client()
        client.head_bucket(Bucket=settings.s3_bucket)
        return True, "ok"
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "unknown")
        return False, f"s3_unavailable:{code}"
    except Exception as exc:  # noqa: BLE001
        return False, f"s3_error:{exc.__class__.__name__}"
