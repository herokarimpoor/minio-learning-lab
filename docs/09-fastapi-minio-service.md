# FastAPI MinIO File Service

## Overview

This chapter integrates MinIO with FastAPI to create a small file-management
service for the fictional MediaVault application.

The API supports:

* MinIO connectivity health checks
* Multipart file uploads
* Streaming file downloads
* Presigned download URLs
* File-size validation
* Filename sanitization
* Object-prefix isolation
* Restricted MinIO application credentials

The service uses the restricted `mediavault-app` identity rather than the
MinIO root administrator credentials.

---

## Application File

The FastAPI application is located at:

```text
app/main.py
```

Run the service with:

```bash
uvicorn app.main:app \
  --host 127.0.0.1 \
  --port 8000
```

Interactive API documentation is available at:

```text
http://127.0.0.1:8000/docs
```

The OpenAPI schema is available at:

```text
http://127.0.0.1:8000/openapi.json
```

---

## Required Configuration

The service reads its MinIO settings from `.env`:

```text
MINIO_ENDPOINT=localhost:9000
MINIO_SECURE=false
MINIO_DOCUMENT_BUCKET=mediavault-documents

MINIO_APP_ACCESS_KEY=mediavault-app
MINIO_APP_SECRET_KEY=<protected-secret>
```

The application does not use:

```text
MINIO_ROOT_USER
MINIO_ROOT_PASSWORD
```

for normal API operations.

The restricted application Policy allows access only under:

```text
users/demo-user-001/
```

The API applies an additional application-level restriction:

```text
users/demo-user-001/api/
```

---

## API Endpoints

### Health Check

```http
GET /health
```

The health endpoint lists one item under the allowed prefix to verify:

* The FastAPI application is running
* MinIO is reachable
* Authentication succeeds
* The configured Policy permits access
* The configured bucket is usable

Example response:

```json
{
  "status": "ok",
  "bucket": "mediavault-documents",
  "prefix": "users/demo-user-001/api/"
}
```

The health check does not use `bucket_exists()` because the restricted Policy
does not grant unrestricted bucket-listing access.

---

### Upload File

```http
POST /api/v1/files
```

The endpoint accepts a multipart file through the `file` field.

Example:

```bash
curl \
  -X POST \
  -F "file=@data/samples/hello-minio.txt" \
  http://127.0.0.1:8000/api/v1/files
```

Each uploaded object receives a generated object name:

```text
users/demo-user-001/api/<uuid>-<sanitized-filename>
```

Example response:

```json
{
  "bucket": "mediavault-documents",
  "object_name": "users/demo-user-001/api/5e9a678c7d9b4b49a2743221b1c26c37-hello-minio.txt",
  "size": 34,
  "etag": "2f5216fd1a1d2a856c7825b4002a55b3",
  "version_id": "aeb751b7-2100-47c0-8703-2663e1464fed"
}
```

The service limits uploads to 10 MiB.

Files above the limit receive:

```http
HTTP/1.1 413 Request Entity Too Large
```

---

## Filename Sanitization

The original filename is sanitized before it becomes part of the MinIO object
name.

Characters outside this set are replaced:

```text
A-Z
a-z
0-9
.
_
-
```

The service also uses `Path(filename).name` so that a supplied path cannot
directly control the destination object path.

A generated UUID prevents simple filename collisions.

---

## Download File

```http
GET /api/v1/files/download?object_name=<object-name>
```

Example:

```bash
curl -G \
  --data-urlencode \
  "object_name=users/demo-user-001/api/example.txt" \
  http://127.0.0.1:8000/api/v1/files/download \
  --output downloaded.txt
```

The endpoint:

1. Validates the object prefix.
2. Reads object metadata.
3. Opens the MinIO object response.
4. Streams object bytes to the client.
5. Closes the MinIO HTTP response.
6. Releases the underlying connection.

The file is not loaded completely into application memory.

The response contains headers such as:

```text
Content-Type
Content-Length
Content-Disposition
ETag
```

---

## Streaming MinIO Responses

`client.get_object()` returns an HTTP response object.

The FastAPI service yields the response in chunks:

```python
for chunk in response.stream(STREAM_CHUNK_SIZE):
    yield chunk
```

The response must always be closed:

```python
response.close()
response.release_conn()
```

Failing to close responses can exhaust the HTTP connection pool over time.

---

## Presigned Download URL

```http
GET /api/v1/files/presigned
```

Parameters:

| Parameter         | Description                       |
| ----------------- | --------------------------------- |
| `object_name`     | Full allowed MinIO object name    |
| `expires_minutes` | URL lifetime from 1 to 60 minutes |

Example:

```bash
curl -G \
  --data-urlencode \
  "object_name=users/demo-user-001/api/example.txt" \
  --data-urlencode "expires_minutes=15" \
  http://127.0.0.1:8000/api/v1/files/presigned
```

Example response:

```json
{
  "object_name": "users/demo-user-001/api/example.txt",
  "expires_minutes": 15,
  "url": "http://localhost:9000/mediavault-documents/..."
}
```

The generated URL can download the object without exposing the MinIO secret
key.

The URL should still be treated as sensitive until it expires.

---

## Prefix Authorization

Before downloading or creating a presigned URL, the service verifies that the
object name starts with:

```text
users/demo-user-001/api/
```

A request for another user's path is rejected:

```bash
curl -i -G \
  --data-urlencode \
  "object_name=users/demo-user-002/private.txt" \
  http://127.0.0.1:8000/api/v1/files/download
```

Expected result:

```http
HTTP/1.1 403 Forbidden
```

Response:

```json
{
  "detail": "Object is outside the allowed prefix."
}
```

This provides two authorization layers:

```text
FastAPI prefix validation
        +
MinIO access Policy
```

Application validation does not replace the MinIO Policy.

The MinIO Policy does not replace application-level business authorization.

---

## Sync MinIO SDK and FastAPI

The MinIO Python SDK performs synchronous network operations.

The endpoints are therefore declared using regular functions:

```python
def upload_file(...):
    ...
```

rather than coroutine functions:

```python
async def upload_file(...):
    ...
```

FastAPI runs regular endpoint functions in a worker thread pool.

This prevents synchronous MinIO operations from directly blocking the main
async event loop.

For high-volume production systems, concurrency limits, timeouts and worker
configuration must still be reviewed.

---

## Tested Workflow

The complete workflow was tested using:

1. `GET /health`
2. Multipart file upload
3. Extraction of the returned object name
4. Streaming API download
5. Byte-for-byte comparison with the source
6. Presigned URL generation
7. Presigned URL download
8. Byte-for-byte verification
9. Rejection of an unauthorized prefix
10. Administrative removal of the exact test Version ID

Successful checks included:

```text
FastAPI download verification succeeded.
Presigned download verification succeeded.
HTTP/1.1 403 Forbidden
The specified version does not exist.
```

---

## Version-Aware Cleanup

The documents bucket has versioning enabled.

The upload response contains the exact Version ID created by the request.

The laboratory object was cleaned up using:

```bash
mcli rm \
  --version-id "$VERSION_ID" \
  "local-minio/mediavault-documents/$OBJECT_NAME"
```

This removes the exact test version instead of creating a delete marker.

Production applications should not normally expose administrative version
deletion directly to ordinary users.

---

## Production Improvements

Before deploying this service to production, add:

* User authentication
* Per-user authorization
* Database records for stored objects
* Request IDs
* Structured logging
* Upload rate limiting
* Content-type validation
* Malware scanning
* Storage quotas
* Metrics and tracing
* TLS
* Reverse-proxy configuration
* Secret-manager integration
* Automated tests
* Graceful MinIO timeout handling
* Multiple Uvicorn workers where appropriate
* Background processing for large files
* Object cleanup and retention workflows

---

## Key Takeaways

* FastAPI can upload files directly to MinIO.
* MinIO objects can be streamed without loading the full file into memory.
* Presigned URLs provide temporary direct object access.
* Applications should use restricted MinIO credentials.
* Prefix validation provides application-level isolation.
* MinIO Policies provide storage-level isolation.
* Filename sanitization reduces unsafe object-name handling.
* Upload-size limits should be enforced.
* MinIO HTTP responses must be closed and released.
* Version IDs make exact cleanup and recovery possible.
