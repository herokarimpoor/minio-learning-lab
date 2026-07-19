"""Create the buckets required by the fictional MediaVault application."""

import os
import sys

from dotenv import load_dotenv
from minio import Minio
from minio.error import S3Error


load_dotenv()


BUCKET_ENVIRONMENT_VARIABLES = (
    "MINIO_IMAGE_BUCKET",
    "MINIO_VIDEO_BUCKET",
    "MINIO_DOCUMENT_BUCKET",
    "MINIO_BACKUP_BUCKET",
)


def required_environment_variable(name: str) -> str:
    """Return a required environment variable or stop with a clear error."""

    value = os.getenv(name)

    if not value:
        raise RuntimeError(
            f"Required environment variable is missing: {name}"
        )

    return value


def create_client() -> Minio:
    """Create a MinIO client from environment variables."""

    endpoint = required_environment_variable("MINIO_ENDPOINT")
    access_key = required_environment_variable("MINIO_ACCESS_KEY")
    secret_key = required_environment_variable("MINIO_SECRET_KEY")

    secure = os.getenv("MINIO_SECURE", "false").lower() == "true"

    return Minio(
        endpoint=endpoint,
        access_key=access_key,
        secret_key=secret_key,
        secure=secure,
    )


def required_bucket_names() -> list[str]:
    """Read the required MediaVault bucket names from the environment."""

    return [
        required_environment_variable(variable_name)
        for variable_name in BUCKET_ENVIRONMENT_VARIABLES
    ]


def ensure_bucket_exists(client: Minio, bucket_name: str) -> None:
    """Create a bucket only when it does not already exist."""

    if client.bucket_exists(bucket_name):
        print(f"Bucket already exists: {bucket_name}")
        return

    client.make_bucket(bucket_name)
    print(f"Bucket created: {bucket_name}")


def main() -> None:
    """Ensure that all MediaVault buckets exist."""

    client = create_client()
    bucket_names = required_bucket_names()

    if len(bucket_names) != len(set(bucket_names)):
        raise RuntimeError("Bucket names must be unique.")

    for bucket_name in bucket_names:
        ensure_bucket_exists(client, bucket_name)

    print("Bucket initialization completed successfully.")


if __name__ == "__main__":
    try:
        main()
    except (S3Error, RuntimeError) as exc:
        print(f"Bucket initialization failed: {exc}", file=sys.stderr)
        sys.exit(1)
