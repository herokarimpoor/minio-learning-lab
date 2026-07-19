"""Test the connection to the local MinIO server."""

import os
import sys

from dotenv import load_dotenv
from minio import Minio
from minio.error import S3Error


load_dotenv(override=True)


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


def main() -> None:
    """Connect to MinIO and list available buckets."""

    client = create_client()
    buckets = client.list_buckets()

    print("Connection to MinIO succeeded.")
    print(f"Number of buckets: {len(buckets)}")

    if not buckets:
        print("No buckets are currently available.")
        return

    print("Buckets:")

    for bucket in buckets:
        print(f"  - {bucket.name}")


if __name__ == "__main__":
    try:
        main()
    except (S3Error, RuntimeError) as exc:
        print(f"Connection test failed: {exc}", file=sys.stderr)
        sys.exit(1)
