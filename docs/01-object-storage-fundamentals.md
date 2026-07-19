# Object Storage Fundamentals

## What is MinIO?

MinIO is a high-performance object storage system compatible with the Amazon
S3 API. Applications can use MinIO to store unstructured data such as:

- Images
- Videos
- Documents
- Audio files
- Machine-learning datasets
- Application artifacts
- Backup archives

MinIO stores data as objects instead of traditional filesystem files or
relational database rows.

## File Storage vs. Object Storage

A traditional filesystem stores a file at a physical path:

```text
/home/user/photos/profile.jpg
```

Object storage identifies data using a bucket name and an object name:

```text
Bucket: mediavault-images
Object: users/demo-user-001/profile.jpg
```

The complete logical identity is:

```text
mediavault-images/users/demo-user-001/profile.jpg
```

Applications normally access this object through the S3 API. They should not
read MinIO's internal storage directory directly.

## Bucket

A bucket is a top-level logical container for objects. It provides a namespace
in which objects are stored.

Example buckets used in this project:

| Bucket | Purpose |
|---|---|
| `mediavault-images` | Image objects |
| `mediavault-videos` | Video objects |
| `mediavault-documents` | Document objects |
| `mediavault-backups` | Backup archives |

Bucket names should:

- Use lowercase letters
- Avoid spaces and underscores
- Be between 3 and 63 characters
- Start and end with a letter or number
- Be unique within the MinIO deployment

## Object

An object consists of:

- Object data
- Object name
- Content type
- Size
- Last-modified time
- ETag
- Optional user-defined metadata
- Optional version identifier

Example:

```text
Bucket:       mediavault-images
Object name:  users/demo-user-001/profile.jpg
Content-Type: image/jpeg
Metadata:     source=profile-upload
```

The object data contains the actual bytes of the file. The object name and
metadata describe how the application identifies and manages those bytes.

## Prefixes and Virtual Folders

MinIO object storage does not use traditional nested directories. Slash
characters inside an object name create prefixes that the console can display
as virtual folders.

For example:

```text
users/demo-user-001/profile.jpg
```

This is one complete object name. The strings `users/` and
`demo-user-001/` are prefixes, not physical directories.

Other examples include:

```text
events/demo-event-001/frame-001.jpg
cameras/demo-camera-001/2026/07/recording-001.mp4
reports/2026/07/monthly-report.pdf
backups/2026/07/application-backup.tar.gz
```

Prefixes make large collections of objects easier to organize and query.

## MinIO in an Application Architecture

An application should store binary files in MinIO and keep searchable business
information in a database.

| System | Example data |
|---|---|
| MinIO | Image, video, PDF, audio or backup bytes |
| PostgreSQL | Owner, title, bucket, object name and creation time |
| Redis | Temporary background job or upload state |
| Application API | Authentication, validation and business rules |

A database record might contain:

```json
{
  "id": "file-001",
  "owner_id": "demo-user-001",
  "bucket": "mediavault-images",
  "object_name": "users/demo-user-001/profile.jpg",
  "content_type": "image/jpeg",
  "size": 184320
}
```

The database does not need to contain the full image. It stores the information
required to locate and manage the object in MinIO.

## Why Not Store Large Files in PostgreSQL?

A relational database can store binary data, but object storage is usually a
better choice for large files because it provides:

- S3-compatible file operations
- Efficient handling of large binary objects
- Independent storage scaling
- Object metadata
- Presigned URLs
- Versioning
- Lifecycle management
- Access policies
- Multipart uploads

PostgreSQL remains responsible for structured, searchable and relational
business data.

## MinIO API and Console

This learning project exposes two different MinIO interfaces:

| Address | Purpose |
|---|---|
| `http://localhost:9000` | S3-compatible API |
| `http://localhost:9001` | Browser-based MinIO Console |

Applications and Python programs connect to port `9000`.

Users and administrators open port `9001` in a browser for inspection and
management.

## Data Flow

A typical upload operation follows this flow:

```text
Client
  |
  v
Application API
  |
  +--> Validate the request
  |
  +--> Upload file bytes to MinIO
  |
  +--> Save bucket and object name in PostgreSQL
  |
  +--> Return the object identifier to the client
```

A typical download operation follows this flow:

```text
Client
  |
  v
Application API
  |
  +--> Check user permission
  |
  +--> Read object information from PostgreSQL
  |
  +--> Download the object from MinIO
  |
  +--> Stream the result to the client
```

The application should control authorization. A private MinIO bucket should not
automatically expose its contents to the public.

## Persistence with Docker Volumes

This project mounts a Docker volume at `/data` inside the MinIO container:

```text
minio_learning_data -> /data
```

The Docker Compose configuration contains:

```yaml
volumes:
  - minio_data:/data
```

The named volume is declared as:

```yaml
volumes:
  minio_data:
    name: minio_learning_data
```

Removing and recreating the container does not delete the volume. Therefore,
objects should remain available after:

```bash
docker compose down
docker compose up -d
```

The following command also removes the project volume and its stored data:

```bash
docker compose down -v
```

Do not use `down -v` when stored objects must be preserved.

## Containers Are Not Permanent Storage

A Docker container has a writable container layer, but that layer is tied to
the container. If MinIO stored its data only inside that layer, deleting the
container could delete the stored objects.

The named volume separates object data from the container lifecycle:

```text
MinIO container
      |
      v
/data inside the container
      |
      v
minio_learning_data Docker volume
      |
      v
Docker-managed storage on the host
```

This is why a persistent volume is essential.

## Example Used in This Learning Lab

This repository uses a fictional application named **MediaVault**.

MediaVault demonstrates how an application can store:

- Images in `mediavault-images`
- Videos in `mediavault-videos`
- Documents in `mediavault-documents`
- Backup archives in `mediavault-backups`

The example contains no production credentials, private addresses or real user
data.

## Key Takeaways

- MinIO is S3-compatible object storage.
- A bucket is a top-level container for objects.
- An object contains data, a name and metadata.
- Prefixes create virtual folder-like organization.
- Applications access MinIO through the S3 API.
- Business metadata can be stored separately in PostgreSQL.
- Docker volumes keep object data independent from the container.
- Private credentials and real data must never be committed to Git.

## Manual Upload with MinIO Console

For the first practical exercise, a bucket named
`manual-learning-bucket` was created through MinIO Console.

The sample object `hello-minio.txt` was then uploaded manually.

![Manual object upload](images/01-manual-object-upload.png)

This exercise confirms that:

- MinIO Console can create and inspect buckets.
- Objects can be uploaded without application code.
- The uploaded object is stored in the persistent Docker volume.
- The object remains available after recreating the MinIO container.
