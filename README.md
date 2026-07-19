# MinIO Learning Lab

A hands-on learning project for exploring MinIO object storage using Docker,
Python, FastAPI, and the S3-compatible API.

The repository uses **MediaVault**, a fictional media-management application,
to demonstrate storing images, videos, documents, and backup files.

## Learning objectives

This project demonstrates:

- Running MinIO with Docker Compose
- Understanding buckets, objects, prefixes, and metadata
- Managing MinIO through the web console and command-line client
- Uploading and downloading objects with Python
- Building an object-storage service with FastAPI
- Creating presigned URLs
- Managing users and access policies
- Enabling versioning and lifecycle rules
- Preserving data with Docker volumes
- Implementing backup and restore procedures
- Applying production security practices

## Project status

The project is under active development. Lessons and runnable examples are
added incrementally.

## Repository structure

```text
minio-learning-lab/
├── app/                 # Reusable application code
├── data/                # Local sample and runtime data
├── docs/                # Learning documentation
├── examples/            # Standalone Python examples
├── policies/            # MinIO access policies
├── scripts/             # Administration and backup scripts
├── tests/               # Automated tests
├── docker-compose.yml
├── requirements.txt
└── README.md
