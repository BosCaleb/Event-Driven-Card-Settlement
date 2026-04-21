"""Object storage adapter for AWS S3 and local simulation."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import unquote_plus

from event_driven_settlement.config import Settings
from event_driven_settlement.domain.exceptions import ObjectReadError


class S3ObjectStorageGateway:
    """Read landing files from S3 or a local folder that mirrors bucket/key layout."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def read_text(self, bucket: str, key: str) -> str:
        """Return UTF-8 object content from the configured storage backend."""
        decoded_key = unquote_plus(key)

        if self._settings.local_s3_root:
            local_path = Path(self._settings.local_s3_root) / bucket / decoded_key
            if not local_path.exists():
                raise ObjectReadError(f"Local S3 object not found: {local_path}")
            return local_path.read_text(encoding="utf-8")

        try:
            import boto3

            client = boto3.client(
                "s3",
                region_name=self._settings.aws_region,
                endpoint_url=self._settings.s3_endpoint_url or None,
                aws_access_key_id=self._settings.aws_access_key_id,
                aws_secret_access_key=self._settings.aws_secret_access_key,
            )
            response = client.get_object(Bucket=bucket, Key=decoded_key)
            return response["Body"].read().decode("utf-8")
        except Exception as exc:
            raise ObjectReadError(f"Failed to read s3://{bucket}/{decoded_key}: {exc}") from exc

