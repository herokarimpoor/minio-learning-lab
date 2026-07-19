# Managing MinIO with the Command-Line Client

## Overview

MinIO Client is a command-line tool for managing MinIO and other
S3-compatible object-storage systems.

It can be used to:

- Configure server aliases
- List buckets and objects
- Create and remove buckets
- Upload and download objects
- Inspect object metadata
- Copy and mirror data
- Manage users, policies and versioning
- Inspect server health and storage usage

## Command-name conflict

On some Linux systems, the command `mc` already belongs to GNU Midnight
Commander, a terminal file manager.

For example:

```bash
mc --version
```

may return:

```text
GNU Midnight Commander
```

To avoid replacing the existing system command, this learning lab installs
MinIO Client as `mcli`.

The two commands remain separate:

| Command | Application |
|---|---|
| `mc` | GNU Midnight Commander |
| `mcli` | MinIO Client |

## Installing MinIO Client

For a Linux AMD64 system:

```bash
cd /tmp
wget -O mcli https://dl.min.io/client/mc/release/linux-amd64/mc
chmod +x mcli
sudo mv mcli /usr/local/bin/mcli
```

Verify the installation:

```bash
which mcli
mcli --version
```

Expected executable path:

```text
/usr/local/bin/mcli
```

## Configuring an alias

An alias gives a short local name to a MinIO server.

Load the local development variables:

```bash
set -a
source .env
set +a
```

Configure the alias without writing credentials directly in the command:

```bash
mcli alias set local-minio \
  "http://$MINIO_ENDPOINT" \
  "$MINIO_ACCESS_KEY" \
  "$MINIO_SECRET_KEY"
```

Inspect the configured alias:

```bash
mcli alias list local-minio
```

The alias configuration is local to the workstation and must not be treated as
application configuration.

## Inspecting the server

Display server information:

```bash
mcli admin info local-minio
```

This command reports:

- Server availability
- MinIO version
- Network health
- Online and offline drives
- Storage-pool information
- Bucket and object counts

Example summary:

```text
Network: 1/1 OK
Drives: 1/1 OK
1 drive online, 0 drives offline
```

Drive usage represents the underlying filesystem used by the Docker volume. It
does not mean that all reported disk usage belongs to this learning project.

## Listing buckets

```bash
mcli ls local-minio
```

The first bucket in this lab was created manually through MinIO Console:

```text
manual-learning-bucket
```

## Creating a bucket

Create a bucket for command-line exercises:

```bash
mcli mb local-minio/cli-learning-bucket
```

The `mb` command means `make bucket`.

List all buckets again:

```bash
mcli ls local-minio
```

## Uploading an object

Upload a local file:

```bash
mcli cp \
  data/samples/hello-minio.txt \
  local-minio/cli-learning-bucket/text/hello-minio.txt
```

The destination contains:

| Component | Value |
|---|---|
| Alias | `local-minio` |
| Bucket | `cli-learning-bucket` |
| Object name | `text/hello-minio.txt` |
| Prefix | `text/` |

The slash in the object name creates a prefix. It does not create a traditional
physical directory.

## Listing objects recursively

```bash
mcli ls --recursive local-minio/cli-learning-bucket
```

Example result:

```text
34B STANDARD text/hello-minio.txt
```

`STANDARD` indicates the object's storage class.

## Inspecting object metadata

```bash
mcli stat \
  local-minio/cli-learning-bucket/text/hello-minio.txt
```

Example properties include:

```text
Name: hello-minio.txt
Size: 34 B
Type: file
Content-Type: text/plain
```

The ETag can be used as an object identity and integrity-related value, but it
must not always be assumed to equal an MD5 checksum. Multipart uploads and
encryption can produce different ETag formats.

## Downloading an object

```bash
mcli cp \
  local-minio/cli-learning-bucket/text/hello-minio.txt \
  data/downloads/hello-minio-downloaded.txt
```

Display the downloaded content:

```bash
cat data/downloads/hello-minio-downloaded.txt
```

## Verifying file integrity

Calculate SHA-256 hashes for the source and downloaded files:

```bash
sha256sum \
  data/samples/hello-minio.txt \
  data/downloads/hello-minio-downloaded.txt
```

Both files should produce the same hash:

```text
665be6d860df220daa474fa488340f23466a4ee76295a1aedcdf8311e4567a95
```

A byte-for-byte comparison can also be performed:

```bash
cmp \
  data/samples/hello-minio.txt \
  data/downloads/hello-minio-downloaded.txt
```

The `cmp` command produces no output when the files are identical.

## Removing an object

The following command removes one object:

```bash
mcli rm \
  local-minio/cli-learning-bucket/text/hello-minio.txt
```

Before deleting an object, verify the complete alias, bucket and object name.

## Removing an empty bucket

After all objects have been removed:

```bash
mcli rb local-minio/cli-learning-bucket
```

The `rb` command means `remove bucket`.

A non-empty bucket is not removed by the normal `rb` command. This protects
stored objects from accidental deletion.

## Useful commands

| Command | Purpose |
|---|---|
| `mcli alias list` | List configured aliases |
| `mcli admin info ALIAS` | Inspect server health |
| `mcli ls ALIAS` | List buckets |
| `mcli mb ALIAS/BUCKET` | Create a bucket |
| `mcli ls ALIAS/BUCKET` | List objects |
| `mcli cp SOURCE DESTINATION` | Copy or transfer an object |
| `mcli stat ALIAS/BUCKET/OBJECT` | Inspect an object |
| `mcli rm ALIAS/BUCKET/OBJECT` | Remove an object |
| `mcli rb ALIAS/BUCKET` | Remove an empty bucket |

## Security considerations

- Do not commit `.env` files.
- Do not publish access keys or secret keys.
- Do not include credentials in screenshots.
- Do not use the MinIO root account for production applications.
- Use a dedicated application identity with a limited access policy.
- Prefer HTTPS for remote or production deployments.
- Verify object names carefully before running removal commands.

## Result

This exercise demonstrated a complete object round trip:

```text
Local file
    |
    | mcli cp
    v
MinIO object
    |
    | mcli cp
    v
Downloaded file
    |
    | sha256sum and cmp
    v
Integrity verified
```
