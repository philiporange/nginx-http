# nginx_http

A Python HTTP client and FUSE filesystem for browsing and downloading from nginx-style directory listings.

This package provides tools for interacting with nginx autoindex pages, allowing you to treat HTTP directory listings as if they were a filesystem. It supports listing directories, walking directory trees, checking file/directory existence, downloading files or entire directory structures, and mounting as a read-only FUSE filesystem.

## Features

- Parse nginx "Index of /path" HTML listings (table format with icons)
- List directory contents with metadata (size, modification time)
- Recursively walk directory trees (similar to os.walk)
- Check for file/directory existence
- Download individual files with optional byte-range support
- Resume interrupted downloads
- Download entire directories, mirroring the remote tree locally
- Mount as read-only FUSE filesystem for transparent file access
- HTTP Basic Authentication support
- Proper handling of percent-encoded URLs and special characters
- Caching for improved FUSE filesystem performance

## Installation

Install the package and its dependencies (`requests`, `beautifulsoup4`, `fusepy`) from the repository root:

```bash
pip install -e .
```

Or install dependencies directly:

```bash
pip install -r requirements.txt
```

Installing the package provides the `nginx-http` command-line entry point (also runnable as `python -m nginx_http.cli`).

## Project Structure

- `nginx_http/__init__.py` — Package exports (`HttpNginxDirectoryClient`, `NginxIndexEntry`, `parse_nginx_index_html`)
- `nginx_http/nginx_http.py` — Core HTTP client, HTML autoindex parser, existence checks, streaming/range downloads, and recursive directory mirroring
- `nginx_http/cli.py` — Command-line interface (`nginx-http` / `python -m nginx_http.cli`)
- `nginx_http/fuse.py` — Read-only FUSE filesystem (`NginxHttpFuse`, `mount_nginx_http`) with TTL directory cache and LRU file cache

## Python API Usage

### Basic Listing

```python
from nginx_http import HttpNginxDirectoryClient

client = HttpNginxDirectoryClient("https://example.com/files/")
entries = client.listdir("")

for entry in entries:
    print(f"{entry.name}: {entry.size} bytes")
```

### With Authentication

```python
client = HttpNginxDirectoryClient(
    "https://example.com/files/",
    auth=("username", "password")
)
entries = client.listdir("subfolder/")
```

### Walking Directory Tree

```python
for dirpath, dirnames, filenames in client.walk(""):
    print(f"Directory: {dirpath}")
    for filename in filenames:
        print(f"  File: {filename}")
```

### Download a File

```python
# Download entire file
client.download("path/to/file.txt", "local_file.txt")

# Download with resume support
client.download("large_file.zip", "local.zip", allow_resume=True)

# Download byte range
client.download("file.bin", "partial.bin", start=0, end=1048575)
```

### Download Entire Directory

```python
client.download_directory("remote_folder/", "./local_folder")
```

### Fetch File Content into Memory

```python
data = client.fetch_bytes("config.json")
import json
config = json.loads(data)
```

### FUSE Filesystem

```python
from nginx_http.fuse import mount_nginx_http

# Mount as filesystem
mount_nginx_http(
    "https://example.com/files/",
    "/mnt/nginx",
    auth=("user", "pass"),
    foreground=True,
    cache_ttl=60,
    max_cache_size=100*1024*1024,
)
```

## Command-Line Usage

After installing the package, use the `nginx-http` command (or `python -m nginx_http.cli`). Global options (`--verbose`/`-v`, `--username`/`-u`, `--password`/`-p`) must be placed **before** the subcommand.

### List Directory Contents

```bash
# List root directory
nginx-http list https://example.com/files/

# List subdirectory
nginx-http list https://example.com/files/ subdir/

# JSON output
nginx-http list https://example.com/files/ --format json

# With authentication
nginx-http --username user --password pass list https://example.com/files/
```

### Walk Directory Tree

```bash
nginx-http walk https://example.com/files/
```

### Download Files

```bash
# Download a file
nginx-http download https://example.com/files/ data.zip

# Download to specific location
nginx-http download https://example.com/files/ data.zip ./local.zip

# Download with resume support
nginx-http download https://example.com/files/ large.zip --resume

# Download byte range
nginx-http download https://example.com/files/ file.bin local.bin \
    --start 0 --end 1048575
```

### Download Directories

```bash
# Download entire directory structure
nginx-http download-dir https://example.com/files/ audiobooks/

# Download to specific location with resume
nginx-http download-dir https://example.com/files/ audiobooks/ \
    ./local_audiobooks --resume
```

### Check Existence

```bash
nginx-http exists https://example.com/files/ config.json
```

### Mount as FUSE Filesystem

```bash
# Create mountpoint
mkdir -p /mnt/nginx

# Mount (foreground mode)
nginx-http mount https://example.com/files/ /mnt/nginx --foreground

# Mount with authentication and custom cache settings
nginx-http --username user --password pass \
    mount https://example.com/files/ /mnt/nginx \
    --cache-ttl 300 \
    --max-cache-size 1073741824

# Unmount (from another terminal)
fusermount -u /mnt/nginx
```

Once mounted, you can access the remote files as if they were local:

```bash
# List files
ls -lh /mnt/nginx/

# Read a file
cat /mnt/nginx/config.json

# Copy a file
cp /mnt/nginx/data.zip ./local_copy.zip

# Use with any tool
grep "pattern" /mnt/nginx/logs/access.log
```

## Authentication

All commands support HTTP Basic Authentication via global command-line arguments (placed before the subcommand) or environment variables:

```bash
# Via arguments
nginx-http --username user --password pass list https://example.com/files/

# Via environment variables
export NGINX_HTTP_USERNAME=user
export NGINX_HTTP_PASSWORD=pass
nginx-http list https://example.com/files/
```

## Nginx Autoindex Format

This package expects the standard nginx autoindex HTML format:
- Page title: "Index of /path"
- Content in an HTML table with columns: icon, name, last modified, size
- Directories end with '/' in the href attribute
- Icon alt text contains "DIR" for directories, "PARENTDIR" for parent link

## FUSE Filesystem Details

The FUSE filesystem provides transparent access to remote nginx directories:

- **Read-only**: All files and directories are mounted read-only
- **Lazy loading**: Files are fetched only when accessed
- **Directory caching**: Directory listings are cached with configurable TTL (default: 60s)
- **File caching**: File contents are cached in memory with LRU eviction (default: 100MB)
- **File attributes**: Sizes and modification times from nginx listings
- **Error handling**: Proper POSIX error codes (ENOENT, EIO, EACCES)

## Requirements

- Python 3.7+
- `requests>=2.20.0`
- `beautifulsoup4>=4.9.0`
- `fusepy>=3.0.0` (required for the CLI and FUSE filesystem; optional if importing only `nginx_http.HttpNginxDirectoryClient`)
