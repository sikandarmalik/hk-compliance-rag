import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.config import settings


def get_s3_client():
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
        config=Config(signature_version="s3v4"),
    )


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
