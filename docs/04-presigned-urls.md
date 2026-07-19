# Presigned URLs

## Overview

MinIO buckets should normally remain private. A client application should not
receive the MinIO access key and secret key in order to download an object.

A presigned URL provides temporary access to a specific S3 operation without
revealing the secret key.

Common uses include:

- Temporary file downloads
- Direct browser downloads
- Time-limited media access
- Temporary upload permission
- Sharing a private object with an authorized user
- Reducing application-server bandwidth usage

## How a presigned URL works

A backend application authenticates the user and checks authorization. It then
asks MinIO to generate a temporary signed URL.

```text
Client
  |
  | authenticated API request
  v
Application backend
  |
  | authorization check
  v
MinIO Python SDK
  |
  | generate signed URL
  v
Temporary URL returned to client
  |
  | HTTP GET without MinIO credentials
  v
Private MinIO object
```

The client receives a temporary URL, not the MinIO secret key.

## Generating a presigned GET URL

The Python SDK generates a download URL with:

```python
url = client.presigned_get_object(
    bucket_name=bucket_name,
    object_name=object_name,
    expires=timedelta(minutes=10),
)
```

The example is available at:

```text
examples/04_presigned_url.py
```

Run it with:

```bash
python examples/04_presigned_url.py
```

## URL components

A presigned S3 URL contains query parameters similar to:

```text
X-Amz-Algorithm
X-Amz-Credential
X-Amz-Date
X-Amz-Expires
X-Amz-SignedHeaders
X-Amz-Signature
```

The signature proves that an authorized identity generated the request.

The URL does not expose the secret key, but the complete URL grants temporary
access and must therefore be protected.

## Expiration

The learning example uses:

```python
URL_EXPIRATION = timedelta(minutes=10)
```

The resulting query includes:

```text
X-Amz-Expires=600
```

After the expiration time, MinIO rejects the URL.

Applications should choose the shortest practical duration. Examples:

| Use case | Example duration |
|---|---|
| Immediate browser download | 1–5 minutes |
| Short processing workflow | 5–15 minutes |
| Temporary media playback | Based on playback requirements |
| Public permanent content | Use a different delivery design |

Long-lived presigned URLs increase the impact of accidental disclosure.

## Anonymous download

The example downloads the object using Python's standard HTTP client:

```python
with urlopen(url, timeout=30) as response:
    data = response.read()
```

No MinIO access key or secret key is provided to `urlopen`. Authorization is
encoded into the temporary signature.

The successful exercise returned:

```text
Anonymous HTTP response: 200
Content-Type: text/plain
```

## Response headers

A presigned URL can request response headers such as a download filename:

```python
response_headers={
    "response-content-disposition": (
        'attachment; filename="sample-document.txt"'
    )
}
```

Because these parameters affect the signed request, they must be included when
the URL is generated. Modifying signed query parameters later invalidates the
signature.

## Integrity verification

The exercise downloaded the object to:

```text
data/downloads/presigned-sample-document.txt
```

It then compared the source and downloaded SHA-256 hashes.

Matching hashes demonstrated that the downloaded object was identical to the
original file.

## Hostname considerations

A presigned URL includes the hostname used when creating the signature.

For this local project, the endpoint is:

```text
localhost:9000
```

This works because both the Python example and browser can reach MinIO using
that address.

In a containerized backend, the application might connect internally using:

```text
minio:9000
```

A user's browser usually cannot resolve the internal Docker hostname `minio`.
Production systems must generate URLs using an externally reachable hostname,
for example:

```text
storage.example.com
```

The external hostname, TLS configuration and reverse proxy must be designed
consistently, otherwise the signature or connection can fail.

## Authorization still belongs to the application

A backend must not generate a presigned URL merely because an object name was
provided.

Before generating a URL, the application should:

1. Authenticate the requester.
2. Load the business record related to the object.
3. Confirm that the requester can access that record.
4. Validate the bucket and object name.
5. Generate a short-lived URL.
6. Record an audit event when appropriate.

Example authorization flow:

```text
User requests file-001
        |
        v
Backend loads file-001 from PostgreSQL
        |
        v
Backend checks owner, role or permission
        |
        v
Backend reads bucket and object name
        |
        v
Backend creates presigned URL
```

The client should not be allowed to select arbitrary buckets and object names.

## Security considerations

Treat a presigned URL as a temporary bearer credential:

- Anyone possessing the URL may use it until it expires.
- Do not commit it to Git.
- Do not store it in permanent database fields.
- Do not include it in screenshots.
- Do not send it to application logs.
- Do not expose it through analytics systems.
- Use HTTPS in remote environments.
- Keep expiration times short.
- Generate it only after authorization.
- Avoid placing sensitive information in object names.

A presigned URL generally cannot be individually revoked without changing
access conditions or removing the target object. Short expiration times limit
this risk.

## Presigned upload URLs

MinIO can also create a temporary URL for uploading an object:

```python
url = client.presigned_put_object(
    bucket_name=bucket_name,
    object_name=object_name,
    expires=timedelta(minutes=10),
)
```

This allows a browser or client to upload directly to MinIO.

The backend must still:

- Authenticate and authorize the requester.
- Generate a controlled object name.
- Restrict the lifetime of the URL.
- Validate the resulting object.
- Enforce size and content policies through the application workflow.

Direct uploads will be explored in a later FastAPI example.

## Result

The exercise demonstrated:

```text
Private object
      |
      | presigned_get_object
      v
Temporary signed URL
      |
      | anonymous HTTP GET
      v
Downloaded file
      |
      | SHA-256 comparison
      v
Integrity verified
```

The bucket remained private throughout the operation.
