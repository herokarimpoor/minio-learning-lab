"""Demonstrate a complete object round trip with the MinIO Python SDK."""

import hashlib
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from minio import Minio
from minio.error import S3Error
from urllib3.exceptions import HTTPError


load_dotenv(override=True)


SOURCE_FILE = Path("data/samples/sample-document.txt")
DOWNLOAD_FILE = Path("data/downloads/sample-document-downloaded.txt")
OBJECT_NAME = "users/demo-user-001/documents/sample-document.txt"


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


def calculate_sha256(file_path: Path) -> str:
    """Calculate the SHA-256 digest of a file without loading it all at once."""

    digest = hashlib.sha256()

    with file_path.open("rb") as file_handle:
        for chunk in iter(lambda: file_handle.read(64 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def ensure_source_file_exists() -> None:
    """Ensure that the source file exists before starting the upload."""

    if not SOURCE_FILE.is_file():
        raise RuntimeError(f"Source file does not exist: {SOURCE_FILE}")


def ensure_bucket_exists(client: Minio, bucket_name: str) -> None:
    """Create the target bucket when it does not already exist."""

    if client.bucket_exists(bucket_name):
        return

    client.make_bucket(bucket_name)
    print(f"Bucket created: {bucket_name}")


def upload_object(client: Minio, bucket_name: str) -> None:
    """Upload the sample document with content type and custom metadata."""

    result = client.fput_object(
        bucket_name=bucket_name,
        object_name=OBJECT_NAME,
        file_path=str(SOURCE_FILE),
        content_type="text/plain",
        metadata={
            "application": "mediavault",
            "owner-id": "demo-user-001",
            "source": "python-sdk-example",
        },
    )

    print("Upload completed.")
    print(f"  Bucket: {result.bucket_name}")
    print(f"  Object: {result.object_name}")
    print(f"  ETag: {result.etag}")
    print(f"  Version ID: {result.version_id or 'not enabled'}")


def list_objects(client: Minio, bucket_name: str) -> None:
    """List objects under the demo user's prefix."""

    prefix = "users/demo-user-001/"

    print(f"Objects under prefix: {prefix}")

    objects = client.list_objects(
        bucket_name=bucket_name,
        prefix=prefix,
        recursive=True,
    )

    object_count = 0

    for stored_object in objects:
        object_count += 1
        print(
            f"  - {stored_object.object_name} "
            f"({stored_object.size} bytes)"
        )

    if object_count == 0:
        raise RuntimeError("The uploaded object was not found.")


def inspect_object(client: Minio, bucket_name: str) -> None:
    """Read object metadata from MinIO."""

    stat = client.stat_object(
        bucket_name=bucket_name,
        object_name=OBJECT_NAME,
    )

    print("Object information:")
    print(f"  Name: {stat.object_name}")
    print(f"  Size: {stat.size} bytes")
    print(f"  Content-Type: {stat.content_type}")
    print(f"  ETag: {stat.etag}")
    print(f"  Last modified: {stat.last_modified}")

    print("  Metadata:")

    for key, value in sorted(stat.metadata.items()):
        if key.lower().startswith("x-amz-meta-"):
            print(f"    {key}: {value}")


def download_object(client: Minio, bucket_name: str) -> None:
    """Download the object into the ignored runtime-data directory."""

    DOWNLOAD_FILE.parent.mkdir(parents=True, exist_ok=True)

    client.fget_object(
        bucket_name=bucket_name,
        object_name=OBJECT_NAME,
        file_path=str(DOWNLOAD_FILE),
    )

    print(f"Download completed: {DOWNLOAD_FILE}")


def verify_download() -> None:
    """Verify that source and downloaded files are identical."""

    source_hash = calculate_sha256(SOURCE_FILE)
    downloaded_hash = calculate_sha256(DOWNLOAD_FILE)

    print("SHA-256 verification:")
    print(f"  Source:     {source_hash}")
    print(f"  Downloaded: {downloaded_hash}")

    if source_hash != downloaded_hash:
        raise RuntimeError("Downloaded file integrity verification failed.")

    print("Integrity verification succeeded.")


def main() -> None:
    """Run the complete object-storage round trip."""

    ensure_source_file_exists()

    client = create_client()
    bucket_name = required_environment_variable("MINIO_DOCUMENT_BUCKET")

    ensure_bucket_exists(client, bucket_name)
    upload_object(client, bucket_name)
    list_objects(client, bucket_name)
    inspect_object(client, bucket_name)
    download_object(client, bucket_name)
    verify_download()

    print("Object round trip completed successfully.")


if __name__ == "__main__":
    try:
        main()
    except (S3Error, HTTPError, RuntimeError, OSError) as exc:
        print(f"Object round trip failed: {exc}", file=sys.stderr)
        sys.exit(1)
