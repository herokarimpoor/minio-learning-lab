import os
import re
import sys
from datetime import timedelta
from pathlib import Path, PurePosixPath
from typing import Iterator
from urllib.parse import quote
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from minio import Minio
from minio.error import S3Error


ALLOWED_PREFIX = "users/demo-user-001/api/"
MAX_UPLOAD_SIZE = 10 * 1024 * 1024
STREAM_CHUNK_SIZE = 64 * 1024


def required_env(name: str) -> str:
    value = os.getenv(name)

    if not value:
        raise RuntimeError(
            f"Required environment variable is missing: {name}"
        )

    return value


def create_client() -> Minio:
    load_dotenv(override=True)

    endpoint = required_env("MINIO_ENDPOINT")
    access_key = required_env("MINIO_APP_ACCESS_KEY")
    secret_key = required_env("MINIO_APP_SECRET_KEY")
    secure = os.getenv("MINIO_SECURE", "false").lower() == "true"

    return Minio(
        endpoint=endpoint,
        access_key=access_key,
        secret_key=secret_key,
        secure=secure,
    )


def sanitize_filename(filename: str) -> str:
    name = Path(filename).name
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", name)
    name = name.strip(".-")

    return name or "upload.bin"


def validate_object_name(object_name: str) -> None:
    if not object_name.startswith(ALLOWED_PREFIX):
        raise HTTPException(
            status_code=403,
            detail="Object is outside the allowed prefix.",
        )

    path = PurePosixPath(object_name)

    if ".." in path.parts or "\\" in object_name:
        raise HTTPException(
            status_code=400,
            detail="Invalid object name.",
        )


def stream_object(response) -> Iterator[bytes]:
    try:
        for chunk in response.stream(STREAM_CHUNK_SIZE):
            yield chunk
    finally:
        response.close()
        response.release_conn()


client = create_client()
bucket_name = required_env("MINIO_DOCUMENT_BUCKET")

app = FastAPI(
    title="MediaVault MinIO API",
    version="1.0.0",
)


@app.get("/health")
def health() -> dict:
    try:
        objects = client.list_objects(
            bucket_name=bucket_name,
            prefix=ALLOWED_PREFIX,
            recursive=True,
        )

        # list_objects() is lazy; consuming one item sends the request.
        next(iter(objects), None)

    except S3Error as error:
        raise HTTPException(
            status_code=503,
            detail=f"MinIO error: {error.code}",
        ) from error

    return {
        "status": "ok",
        "bucket": bucket_name,
        "prefix": ALLOWED_PREFIX,
    }


@app.post("/api/v1/files")
def upload_file(
    file: UploadFile = File(...),
) -> dict:
    filename = sanitize_filename(file.filename or "upload.bin")

    file.file.seek(0, os.SEEK_END)
    size = file.file.tell()
    file.file.seek(0)

    if size > MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File exceeds the 10 MiB limit.",
        )

    object_name = (
        f"{ALLOWED_PREFIX}"
        f"{uuid4().hex}-{filename}"
    )

    try:
        result = client.put_object(
            bucket_name=bucket_name,
            object_name=object_name,
            data=file.file,
            length=size,
            content_type=(
                file.content_type
                or "application/octet-stream"
            ),
            metadata={
                "application": "mediavault",
                "original-filename": filename,
            },
        )
    except S3Error as error:
        raise HTTPException(
            status_code=502,
            detail=f"MinIO upload failed: {error.code}",
        ) from error
    finally:
        file.file.close()

    return {
        "bucket": bucket_name,
        "object_name": object_name,
        "size": size,
        "etag": result.etag,
        "version_id": result.version_id,
    }


@app.get("/api/v1/files/download")
def download_file(
    object_name: str = Query(...),
) -> StreamingResponse:
    validate_object_name(object_name)

    try:
        stat = client.stat_object(
            bucket_name=bucket_name,
            object_name=object_name,
        )

        response = client.get_object(
            bucket_name=bucket_name,
            object_name=object_name,
        )
    except S3Error as error:
        status_code = 404 if error.code == "NoSuchKey" else 502

        raise HTTPException(
            status_code=status_code,
            detail=f"MinIO download failed: {error.code}",
        ) from error

    filename = PurePosixPath(object_name).name

    return StreamingResponse(
        stream_object(response),
        media_type=(
            stat.content_type
            or "application/octet-stream"
        ),
        headers={
            "Content-Disposition": (
                "attachment; "
                f"filename*=UTF-8''{quote(filename)}"
            ),
            "Content-Length": str(stat.size),
            "ETag": stat.etag,
        },
    )


@app.get("/api/v1/files/presigned")
def create_presigned_download(
    object_name: str = Query(...),
    expires_minutes: int = Query(
        default=15,
        ge=1,
        le=60,
    ),
) -> dict:
    validate_object_name(object_name)

    try:
        client.stat_object(
            bucket_name=bucket_name,
            object_name=object_name,
        )

        url = client.presigned_get_object(
            bucket_name=bucket_name,
            object_name=object_name,
            expires=timedelta(
                minutes=expires_minutes
            ),
        )
    except S3Error as error:
        status_code = 404 if error.code == "NoSuchKey" else 502

        raise HTTPException(
            status_code=status_code,
            detail=f"MinIO operation failed: {error.code}",
        ) from error

    return {
        "object_name": object_name,
        "expires_minutes": expires_minutes,
        "url": url,
    }


if __name__ == "__main__":
    print(
        "Run with: uvicorn app.main:app --reload",
        file=sys.stderr,
    )
