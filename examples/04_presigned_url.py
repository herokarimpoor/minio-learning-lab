"""Generate and verify a temporary presigned download URL."""

import hashlib
import os
import sys
from datetime import timedelta
from pathlib import Path
from urllib.error import HTTPError as UrlHTTPError
from urllib.error import URLError
from urllib.request import urlopen

from dotenv import load_dotenv
from minio import Minio
from minio.error import S3Error
from urllib3.exceptions import HTTPError as NetworkHTTPError


load_dotenv(override=True)


SOURCE_FILE = Path("data/samples/sample-document.txt")
DOWNLOAD_FILE = Path("data/downloads/presigned-sample-document.txt")
OBJECT_NAME = "users/demo-user-001/documents/sample-document.txt"
URL_EXPIRATION = timedelta(minutes=10)


def required_environment_variable(name: str) -> str:
    """Return a required environment variable."""

    value = os.getenv(name)

    if not value:
        raise RuntimeError(
            f"Required environment variable is missing: {name}"
        )

    return value


def create_client() -> Minio:
    """Create a MinIO client from environment variables."""

    return Minio(
        endpoint=required_environment_variable("MINIO_ENDPOINT"),
        access_key=required_environment_variable("MINIO_ACCESS_KEY"),
        secret_key=required_environment_variable("MINIO_SECRET_KEY"),
        secure=os.getenv("MINIO_SECURE", "false").lower() == "true",
    )


def calculate_sha256(file_path: Path) -> str:
    """Calculate a file's SHA-256 digest incrementally."""

    digest = hashlib.sha256()

    with file_path.open("rb") as file_handle:
        for chunk in iter(lambda: file_handle.read(64 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def ensure_object_exists(
    client: Minio,
    bucket_name: str,
) -> None:
    """Raise an error when the target object does not exist."""

    client.stat_object(
        bucket_name=bucket_name,
        object_name=OBJECT_NAME,
    )


def create_presigned_url(
    client: Minio,
    bucket_name: str,
) -> str:
    """Create a temporary signed GET URL."""

    return client.presigned_get_object(
        bucket_name=bucket_name,
        object_name=OBJECT_NAME,
        expires=URL_EXPIRATION,
        response_headers={
            "response-content-disposition": (
                'attachment; filename="sample-document.txt"'
            )
        },
    )


def download_without_credentials(url: str) -> None:
    """Download the object using only the temporary URL."""

    DOWNLOAD_FILE.parent.mkdir(parents=True, exist_ok=True)

    with urlopen(url, timeout=30) as response:
        if response.status != 200:
            raise RuntimeError(
                f"Unexpected HTTP status: {response.status}"
            )

        with DOWNLOAD_FILE.open("wb") as file_handle:
            while True:
                chunk = response.read(64 * 1024)

                if not chunk:
                    break

                file_handle.write(chunk)

        print(f"Anonymous HTTP response: {response.status}")
        print(
            "Content-Type: "
            f"{response.headers.get('Content-Type', 'unknown')}"
        )


def verify_download() -> None:
    """Verify that the temporary download matches the source file."""

    if not SOURCE_FILE.is_file():
        raise RuntimeError(f"Source file does not exist: {SOURCE_FILE}")

    source_hash = calculate_sha256(SOURCE_FILE)
    downloaded_hash = calculate_sha256(DOWNLOAD_FILE)

    print("SHA-256 verification:")
    print(f"  Source:     {source_hash}")
    print(f"  Downloaded: {downloaded_hash}")

    if source_hash != downloaded_hash:
        raise RuntimeError("Presigned download integrity check failed.")

    print("Presigned download integrity verification succeeded.")


def main() -> None:
    """Generate a presigned URL and verify anonymous access."""

    client = create_client()
    bucket_name = required_environment_variable("MINIO_DOCUMENT_BUCKET")

    ensure_object_exists(client, bucket_name)

    url = create_presigned_url(client, bucket_name)

    print("Presigned GET URL generated successfully.")
    print(f"Expires in: {URL_EXPIRATION}")
    print("")
    print("Temporary URL:")
    print(url)
    print("")
    print(
        "Warning: treat this URL as a temporary credential "
        "until it expires."
    )

    download_without_credentials(url)
    verify_download()

    print(f"Downloaded file: {DOWNLOAD_FILE}")
    print("Presigned URL exercise completed successfully.")


if __name__ == "__main__":
    try:
        main()
    except (
        S3Error,
        NetworkHTTPError,
        UrlHTTPError,
        URLError,
        RuntimeError,
        OSError,
    ) as exc:
        print(f"Presigned URL exercise failed: {exc}", file=sys.stderr)
        sys.exit(1)
