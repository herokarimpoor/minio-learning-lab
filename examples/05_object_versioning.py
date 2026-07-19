import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from minio import Minio
from minio.error import S3Error
from urllib3.exceptions import HTTPError


BUCKET_NAME = "mediavault-documents"
OBJECT_NAME = "users/demo-user-001/documents/versioned-profile.txt"
DOWNLOAD_DIRECTORY = Path("data/downloads/versioning")


def create_client() -> Minio:
    load_dotenv(override=True)

    endpoint = os.getenv("MINIO_ENDPOINT")
    access_key = os.getenv("MINIO_ROOT_USER")
    secret_key = os.getenv("MINIO_ROOT_PASSWORD")
    secure = os.getenv("MINIO_SECURE", "false").lower() == "true"

    if not endpoint or not access_key or not secret_key:
        raise RuntimeError(
            "MINIO_ENDPOINT, MINIO_ROOT_USER and "
            "MINIO_ROOT_PASSWORD must be defined."
        )

    return Minio(
        endpoint=endpoint,
        access_key=access_key,
        secret_key=secret_key,
        secure=secure,
    )


def upload_version(
    client: Minio,
    source_file: Path,
    version_number: int,
) -> str:
    content = (
        "MediaVault Versioning Example\n\n"
        f"Document version: {version_number}\n"
        "Owner: demo-user-001\n"
        "Environment: learning-lab\n"
    )

    source_file.write_text(content, encoding="utf-8")

    result = client.fput_object(
        bucket_name=BUCKET_NAME,
        object_name=OBJECT_NAME,
        file_path=str(source_file),
        content_type="text/plain",
        metadata={
            "application": "mediavault",
            "owner-id": "demo-user-001",
            "document-version": str(version_number),
        },
    )

    version_id = result.version_id

    if not version_id:
        raise RuntimeError(
            "No version ID was returned. "
            "Verify that bucket versioning is enabled."
        )

    print(f"Uploaded logical version {version_number}:")
    print(f"  Object: {OBJECT_NAME}")
    print(f"  Version ID: {version_id}")
    print(f"  ETag: {result.etag}")

    return version_id


def download_version(
    client: Minio,
    version_id: str,
    destination: Path,
) -> None:
    client.fget_object(
        bucket_name=BUCKET_NAME,
        object_name=OBJECT_NAME,
        file_path=str(destination),
        version_id=version_id,
    )

    print(f"Downloaded version ID: {version_id}")
    print(f"  Destination: {destination}")
    print("  Content:")
    print(destination.read_text(encoding="utf-8"))


def list_object_versions(client: Minio) -> None:
    print("Stored object versions:")

    objects = client.list_objects(
        bucket_name=BUCKET_NAME,
        prefix=OBJECT_NAME,
        recursive=True,
        include_version=True,
    )

    found = False

    for object_info in objects:
        found = True

        print(f"  Name: {object_info.object_name}")
        print(f"  Version ID: {object_info.version_id}")
        print(f"  Latest: {object_info.is_latest}")
        print(f"  Delete marker: {object_info.is_delete_marker}")
        print(f"  Size: {object_info.size} bytes")
        print()

    if not found:
        raise RuntimeError("No versions were found.")


def main() -> None:
    source_file = DOWNLOAD_DIRECTORY / "versioned-profile-source.txt"
    first_download = DOWNLOAD_DIRECTORY / "version-1.txt"
    second_download = DOWNLOAD_DIRECTORY / "version-2.txt"

    DOWNLOAD_DIRECTORY.mkdir(parents=True, exist_ok=True)

    client = create_client()

    if not client.bucket_exists(BUCKET_NAME):
        raise RuntimeError(f"Bucket does not exist: {BUCKET_NAME}")

    version_1_id = upload_version(
        client=client,
        source_file=source_file,
        version_number=1,
    )

    version_2_id = upload_version(
        client=client,
        source_file=source_file,
        version_number=2,
    )

    print()
    list_object_versions(client)

    print("Downloading both versions independently:")
    download_version(
        client=client,
        version_id=version_1_id,
        destination=first_download,
    )
    download_version(
        client=client,
        version_id=version_2_id,
        destination=second_download,
    )

    version_1_content = first_download.read_text(encoding="utf-8")
    version_2_content = second_download.read_text(encoding="utf-8")

    if "Document version: 1" not in version_1_content:
        raise RuntimeError("Version 1 verification failed.")

    if "Document version: 2" not in version_2_content:
        raise RuntimeError("Version 2 verification failed.")

    print("Version verification succeeded.")
    print("Object versioning exercise completed successfully.")


if __name__ == "__main__":
    try:
        main()
    except (S3Error, HTTPError, OSError, RuntimeError) as error:
        print(f"Versioning exercise failed: {error}", file=sys.stderr)
        sys.exit(1)
