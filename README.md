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

```bash
pip install requests beautifulsoup4 fusepy
```

Then install the package:

```bash
pip install -e .
```

Or add to `requirements.txt`:
```
requests
beautifulsoup4
fusepy
```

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

The package includes a comprehensive CLI tool with multiple commands.

### List Directory Contents

```bash
# List root directory
python -m nginx_http.cli list https://example.com/files/

# List subdirectory
python -m nginx_http.cli list https://example.com/files/ subdir/

# JSON output
python -m nginx_http.cli list https://example.com/files/ --format json

# With authentication
python -m nginx_http.cli list https://example.com/files/ \
    --username user --password pass
```

### Walk Directory Tree

```bash
python -m nginx_http.cli walk https://example.com/files/
```

### Download Files

```bash
# Download a file
python -m nginx_http.cli download https://example.com/files/ data.zip

# Download to specific location
python -m nginx_http.cli download https://example.com/files/ data.zip ./local.zip

# Download with resume support
python -m nginx_http.cli download https://example.com/files/ large.zip --resume

# Download byte range
python -m nginx_http.cli download https://example.com/files/ file.bin local.bin \
    --start 0 --end 1048575
```

### Download Directories

```bash
# Download entire directory structure
python -m nginx_http.cli download-dir https://example.com/files/ audiobooks/

# Download to specific location with resume
python -m nginx_http.cli download-dir https://example.com/files/ audiobooks/ \
    ./local_audiobooks --resume
```

### Check Existence

```bash
python -m nginx_http.cli exists https://example.com/files/ config.json
```

### Mount as FUSE Filesystem

```bash
# Create mountpoint
mkdir -p /mnt/nginx

# Mount (foreground mode)
python -m nginx_http.cli mount https://example.com/files/ /mnt/nginx --foreground

# Mount with authentication and custom cache settings
python -m nginx_http.cli mount https://example.com/files/ /mnt/nginx \
    --username user --password pass \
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

All commands support HTTP Basic Authentication via command-line arguments or environment variables:

```bash
# Via arguments
python -m nginx_http.cli list https://example.com/files/ --username user --password pass

# Via environment variables
export NGINX_HTTP_USERNAME=user
export NGINX_HTTP_PASSWORD=pass
python -m nginx_http.cli list https://example.com/files/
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
- requests
- beautifulsoup4
- fusepy (for FUSE filesystem support)

## Author

Philip Orange <git@philiporange.com>

## License

CC0 - No rights reserved
