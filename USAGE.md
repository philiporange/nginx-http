# nginx_http Usage Guide

A Python HTTP client and FUSE filesystem for browsing and downloading from nginx-style directory listings.

## Quick Start

```python
from nginx_http import HttpNginxDirectoryClient

# Create client
client = HttpNginxDirectoryClient("https://example.com/files/")

# List directory contents
entries = client.listdir("")
for entry in entries:
    print(f"{entry.name}: {entry.size} bytes")

# Download a file
client.download("data.zip", "./local_data.zip")
```

Or via command-line (using the installed `nginx-http` entry point or `python -m nginx_http.cli`):

```bash
# List directory
nginx-http list https://example.com/files/

# Download a file
nginx-http download https://example.com/files/ data.zip
```

## Installation

### Prerequisites

- Python 3.7+
- pip

### Install Dependencies

```bash
pip install requests beautifulsoup4 fusepy
```

### Install Package

From source directory:

```bash
pip install -e .
```

Or install requirements directly:

```bash
pip install -r requirements.txt
```

## Basic Usage

### Python API

#### Listing Directory Contents

```python
from nginx_http import HttpNginxDirectoryClient

client = HttpNginxDirectoryClient("https://example.com/files/")

# List root directory
entries = client.listdir("")

# List subdirectory
entries = client.listdir("subfolder/")

# Print entries
for entry in entries:
    type_str = "DIR" if entry.is_dir else "FILE"
    size_str = f"{entry.size} bytes" if entry.size else "unknown"
    print(f"{type_str}: {entry.name} ({size_str})")
```

**Output:**
```
DIR: documents (unknown)
FILE: readme.txt (1523 bytes)
FILE: data.zip (15728640 bytes)
```

#### Walking Directory Trees

```python
# Recursively walk entire directory structure
for dirpath, dirnames, filenames in client.walk(""):
    print(f"Directory: {dirpath or '(root)'}")
    for dirname in dirnames:
        print(f"  [DIR]  {dirname}/")
    for filename in filenames:
        print(f"  [FILE] {filename}")
```

**Output:**
```
Directory: (root)
  [DIR]  documents/
  [DIR]  images/
  [FILE] readme.txt

Directory: documents
  [FILE] report.pdf
  [FILE] notes.txt

Directory: images
  [FILE] photo1.jpg
  [FILE] photo2.jpg
```

#### Downloading Files

```python
# Download entire file
client.download("data.zip", "./local_data.zip")

# Download with resume support (continues interrupted downloads)
client.download("large_file.bin", "./large_file.bin", allow_resume=True)

# Download specific byte range
client.download("video.mp4", "./preview.mp4", start=0, end=1048575)  # First 1MB

# Download to file-like object
with open("output.bin", "wb") as f:
    client.download("remote.bin", f)
```

#### Downloading Entire Directories

```python
# Download entire directory structure
client.download_directory("documents/", "./local_documents")

# With resume support for all files
client.download_directory("large_dataset/", "./dataset", allow_resume=True)
```

This creates a mirrored directory structure locally:
```
./local_documents/
├── report.pdf
├── notes.txt
└── archive/
    ├── 2023.pdf
    └── 2024.pdf
```

#### Fetching Files into Memory

```python
# Fetch entire file as bytes
data = client.fetch_bytes("config.json")
import json
config = json.loads(data)
print(config)

# Fetch byte range into memory
header = client.fetch_bytes("data.bin", start=0, end=1023)  # First 1KB
```

#### Checking Existence

```python
# Check if path exists (file or directory)
if client.exists("data.zip"):
    print("File exists")

# Check specifically for file
if client.isfile("data.zip"):
    print("It's a file")

# Check specifically for directory
if client.isdir("documents/"):
    print("It's a directory")
```

### Command-Line Interface

After `pip install -e .`, the CLI is available as `nginx-http` (or via `python -m nginx_http.cli`).

**Global options** (must appear **before** the subcommand):
- `-v`, `--verbose`: Enable debug logging
- `-u`, `--username USERNAME`: HTTP Basic Auth username (fallback: `NGINX_HTTP_USERNAME`)
- `-p`, `--password PASSWORD`: HTTP Basic Auth password (fallback: `NGINX_HTTP_PASSWORD`)

**Subcommands and options:**
- `list BASE_URL [PATH]` — `-f`, `--format {table,json,simple}` (default: `table`)
- `walk BASE_URL [PATH]`
- `download BASE_URL REMOTE_PATH [LOCAL_PATH]` — `--resume`, `--start N`, `--end N`
- `download-dir BASE_URL REMOTE_DIR [LOCAL_DIR]` — `--resume`
- `exists BASE_URL PATH`
- `mount BASE_URL MOUNTPOINT` — `-f`, `--foreground`, `--cache-ttl SECONDS` (default: `60`), `--max-cache-size BYTES` (default: `104857600`)

#### List Directory Contents

```bash
# List root directory in table format
python -m nginx_http.cli list https://example.com/files/
```

**Output:**
```
TYPE  PATH                                                         SIZE       MODIFIED
-----------------------------------------------------------------------------------------------
DIR   documents/                                                   -          2024-03-15 10:30
FILE  readme.txt                                                   1.5KB      2024-03-15 09:45
FILE  data.zip                                                     15.0MB     2024-03-14 14:22
```

```bash
# List subdirectory
python -m nginx_http.cli list https://example.com/files/ documents/

# JSON output
python -m nginx_http.cli list https://example.com/files/ --format json
```

**JSON Output:**
```json
[
  {
    "name": "documents",
    "path": "documents/",
    "is_dir": true,
    "size": null,
    "modified": "2024-03-15T10:30:00",
    "raw_size": "-",
    "raw_modified": "2024-03-15 10:30"
  },
  {
    "name": "readme.txt",
    "path": "readme.txt",
    "is_dir": false,
    "size": 1523,
    "modified": "2024-03-15T09:45:00",
    "raw_size": "1.5K",
    "raw_modified": "2024-03-15 09:45"
  }
]
```

```bash
# Simple format (paths only)
python -m nginx_http.cli list https://example.com/files/ --format simple
```

**Simple Output:**
```
documents/
readme.txt
data.zip
```

#### Walk Directory Tree

```bash
python -m nginx_http.cli walk https://example.com/files/
```

**Output:**
```
Directory: (root)
  Subdirectories:
    documents/
    images/
  Files:
    readme.txt

Directory: documents
  Files:
    report.pdf
    notes.txt
```

#### Download Files

```bash
# Download file (uses basename as local filename)
python -m nginx_http.cli download https://example.com/files/ data.zip

# Download to specific path
python -m nginx_http.cli download https://example.com/files/ data.zip ./local_data.zip

# Download with resume support
python -m nginx_http.cli download https://example.com/files/ large_file.bin --resume

# Download byte range (first 1MB)
python -m nginx_http.cli download https://example.com/files/ video.mp4 preview.mp4 \
    --start 0 --end 1048575
```

**Output:**
```
Downloading data.zip -> ./local_data.zip
Download complete: ./local_data.zip
```

#### Download Directories

```bash
# Download entire directory structure
python -m nginx_http.cli download-dir https://example.com/files/ documents/

# Download to specific location
python -m nginx_http.cli download-dir https://example.com/files/ documents/ ./local_docs

# With resume support
python -m nginx_http.cli download-dir https://example.com/files/ large_dataset/ ./dataset --resume
```

**Output:**
```
Downloading directory documents/ -> documents
This will mirror the entire remote directory structure locally.
Directory download complete: documents
```

#### Check Existence

```bash
python -m nginx_http.cli exists https://example.com/files/ data.zip
```

**Output (exit code 0):**
```
EXISTS: data.zip
```

**Output (exit code 1):**
```
NOT FOUND: missing.txt
```

#### Mount as FUSE Filesystem

```bash
# Create mountpoint
mkdir -p /mnt/nginx

# Mount in foreground (Ctrl+C to unmount)
python -m nginx_http.cli mount https://example.com/files/ /mnt/nginx --foreground

# Mount in background
python -m nginx_http.cli mount https://example.com/files/ /mnt/nginx

# Or run the FUSE module directly (always mounts in foreground)
python -m nginx_http.fuse https://example.com/files/ /mnt/nginx [USERNAME] [PASSWORD]

# Unmount
fusermount -u /mnt/nginx
```

Once mounted, access files like a normal filesystem:

```bash
# List files
ls -lh /mnt/nginx/

# Read file
cat /mnt/nginx/readme.txt

# Copy file
cp /mnt/nginx/data.zip ./local_copy.zip

# Search file
grep "error" /mnt/nginx/logs/application.log

# Use with any tool
python analyze.py --input /mnt/nginx/data/results.csv
```

## API Reference

### HttpNginxDirectoryClient

Main client class for interacting with nginx directory listings.

#### Constructor

```python
HttpNginxDirectoryClient(
    base_url: str,
    session: Optional[requests.Session] = None,
    timeout: Optional[float] = 30.0,
    auth: Optional[Tuple[str, str]] = None
)
```

**Parameters:**
- `base_url` (str): Base URL of nginx directory (e.g., "https://example.com/files/")
- `session` (requests.Session, optional): Custom requests session for connection pooling
- `timeout` (float, optional): HTTP request timeout in seconds (default: 30.0)
- `auth` (Tuple[str, str], optional): HTTP Basic Auth credentials as (username, password)

**Example:**
```python
client = HttpNginxDirectoryClient(
    "https://example.com/files/",
    timeout=60.0,
    auth=("username", "password")
)
```

#### listdir()

```python
listdir(path: str = "") -> List[NginxIndexEntry]
```

List contents of a directory.

**Parameters:**
- `path` (str): Directory path relative to base_url (default: "" for root)

**Returns:**
- List[NginxIndexEntry]: List of directory entries

**Example:**
```python
entries = client.listdir("documents/")
for entry in entries:
    print(entry.name, entry.size, entry.modified)
```

#### walk()

```python
walk(top: str = "") -> Iterator[Tuple[str, List[str], List[str]]]
```

Recursively walk directory tree (similar to os.walk).

**Parameters:**
- `top` (str): Starting directory path (default: "" for root)

**Yields:**
- Tuple of (dirpath, dirnames, filenames)
  - `dirpath` (str): Current directory path
  - `dirnames` (List[str]): Subdirectory names
  - `filenames` (List[str]): File names

**Example:**
```python
for dirpath, dirnames, filenames in client.walk(""):
    print(f"Directory: {dirpath}")
    print(f"  Subdirs: {dirnames}")
    print(f"  Files: {filenames}")
```

#### download()

```python
download(
    path: str,
    dest: Union[str, file-like],
    start: Optional[int] = None,
    end: Optional[int] = None,
    chunk_size: int = 64 * 1024,
    allow_resume: bool = False
) -> None
```

Download a file.

**Parameters:**
- `path` (str): Remote file path relative to base_url
- `dest` (str or file-like): Destination path or file object
- `start` (int, optional): Starting byte offset (inclusive)
- `end` (int, optional): Ending byte offset (inclusive)
- `chunk_size` (int): Download chunk size in bytes (default: 64KB)
- `allow_resume` (bool): Resume interrupted download (default: False)

**Example:**
```python
# Simple download
client.download("data.zip", "./data.zip")

# Resume support
client.download("large.bin", "./large.bin", allow_resume=True)

# Byte range
client.download("video.mp4", "./preview.mp4", start=0, end=1048575)
```

#### fetch_bytes()

```python
fetch_bytes(
    path: str,
    start: Optional[int] = None,
    end: Optional[int] = None
) -> bytes
```

Fetch file content into memory.

**Parameters:**
- `path` (str): Remote file path
- `start` (int, optional): Starting byte offset
- `end` (int, optional): Ending byte offset

**Returns:**
- bytes: File content

**Example:**
```python
data = client.fetch_bytes("config.json")
config = json.loads(data)
```

#### download_directory()

```python
download_directory(
    remote_dir: str,
    local_root: str,
    allow_resume: bool = False,
    chunk_size: int = 64 * 1024
) -> None
```

Recursively download entire directory structure.

**Parameters:**
- `remote_dir` (str): Remote directory path
- `local_root` (str): Local directory where structure will be mirrored
- `allow_resume` (bool): Resume interrupted downloads (default: False)
- `chunk_size` (int): Download chunk size in bytes (default: 64KB)

**Example:**
```python
client.download_directory("audiobooks/", "./local_audiobooks", allow_resume=True)
```

#### exists()

```python
exists(path: str) -> bool
```

Check if path exists (file or directory).

**Parameters:**
- `path` (str): Path to check

**Returns:**
- bool: True if exists, False otherwise

#### isfile()

```python
isfile(path: str) -> bool
```

Check if path is a file.

#### isdir()

```python
isdir(path: str) -> bool
```

Check if path is a directory.

### NginxIndexEntry

Data class representing a directory entry.

**Attributes:**
- `name` (str): Display name
- `path` (str): Path relative to base_url
- `href` (str): Raw href from HTML
- `is_dir` (bool): True if directory
- `size` (int or None): Size in bytes (None if unknown)
- `modified` (datetime or None): Last modified timestamp
- `raw_size` (str or None): Original size string from HTML
- `raw_modified` (str or None): Original modified string from HTML

**Example:**
```python
entry = entries[0]
print(f"Name: {entry.name}")
print(f"Is directory: {entry.is_dir}")
print(f"Size: {entry.size} bytes")
print(f"Modified: {entry.modified.isoformat()}")
```

### parse_nginx_index_html()

```python
parse_nginx_index_html(
    html: str,
    current_dir: str = ""
) -> List[NginxIndexEntry]
```

Parse raw nginx autoindex HTML (table format) into a list of `NginxIndexEntry` objects. Parent directory rows (`PARENTDIR` icon alt text or `"Parent Directory"` link text) are skipped.

**Parameters:**
- `html` (str): Raw HTML of the directory listing page
- `current_dir` (str): Directory path relative to base URL (default: `""`)

**Returns:**
- `List[NginxIndexEntry]`: Parsed entries (empty list if no `<table>` is found)

### FUSE Classes and Functions

#### NginxHttpFuse

```python
from nginx_http.fuse import NginxHttpFuse

fs = NginxHttpFuse(
    client: HttpNginxDirectoryClient,
    cache_ttl: int = 60,
    max_cache_size: int = 100 * 1024 * 1024
)
fs.mount(mountpoint: str, foreground: bool = False, **kwargs)
fs.unmount()
```

Read-only FUSE `Operations` implementation backed by `HttpNginxDirectoryClient`, with a TTL directory listing cache (`DirectoryCache`) and an in-memory LRU file cache (`LRUCache`). On first read of a file, `read()` fetches the full file via `client.fetch_bytes()` and caches it in memory.

#### mount_nginx_http()

```python
mount_nginx_http(
    base_url: str,
    mountpoint: str,
    auth: Optional[Tuple[str, str]] = None,
    foreground: bool = False,
    cache_ttl: int = 60,
    max_cache_size: int = 100 * 1024 * 1024,
    **fuse_kwargs
) -> None
```

Mount nginx HTTP directory as FUSE filesystem.

**Parameters:**
- `base_url` (str): Base URL of nginx directory
- `mountpoint` (str): Local directory to mount at (must exist)
- `auth` (Tuple[str, str], optional): HTTP Basic Auth credentials
- `foreground` (bool): Run in foreground mode (default: False)
- `cache_ttl` (int): Directory cache TTL in seconds (default: 60)
- `max_cache_size` (int): Max file cache size in bytes (default: 100MB)
- `**fuse_kwargs`: Additional FUSE options

**Example:**
```python
from nginx_http.fuse import mount_nginx_http

mount_nginx_http(
    "https://example.com/files/",
    "/mnt/nginx",
    auth=("user", "pass"),
    foreground=True,
    cache_ttl=300,
    max_cache_size=1073741824  # 1GB
)
```

## Configuration

### Authentication

HTTP Basic Authentication is supported via multiple methods.

#### Python API

```python
client = HttpNginxDirectoryClient(
    "https://example.com/files/",
    auth=("username", "password")
)
```

#### Command-Line Arguments

Global authentication flags (`--username`/`-u` and `--password`/`-p`) must be placed **before** the subcommand:

```bash
nginx-http --username myuser --password mypass \
    list https://example.com/files/
```

#### Environment Variables

```bash
export NGINX_HTTP_USERNAME=myuser
export NGINX_HTTP_PASSWORD=mypass

python -m nginx_http.cli list https://example.com/files/
```

### Timeouts

Configure HTTP request timeouts:

```python
# 60 second timeout
client = HttpNginxDirectoryClient(
    "https://example.com/files/",
    timeout=60.0
)
```

### Custom Session

Use custom requests.Session for advanced configuration:

```python
import requests

session = requests.Session()
session.headers.update({'User-Agent': 'MyApp/1.0'})
session.verify = '/path/to/ca-bundle.crt'

client = HttpNginxDirectoryClient(
    "https://example.com/files/",
    session=session
)
```

### FUSE Cache Settings

Control FUSE filesystem caching behavior:

```python
from nginx_http.fuse import mount_nginx_http

mount_nginx_http(
    "https://example.com/files/",
    "/mnt/nginx",
    cache_ttl=300,              # Cache directory listings for 5 minutes
    max_cache_size=1073741824   # Cache up to 1GB of file content
)
```

Or via CLI:

```bash
python -m nginx_http.cli mount https://example.com/files/ /mnt/nginx \
    --cache-ttl 300 \
    --max-cache-size 1073741824
```

### CLI Output Formats

Choose output format for list command:

```bash
# Table format (default)
python -m nginx_http.cli list https://example.com/files/ --format table

# JSON format
python -m nginx_http.cli list https://example.com/files/ --format json

# Simple format (paths only)
python -m nginx_http.cli list https://example.com/files/ --format simple
```

### Verbose Logging

Enable verbose logging for debugging:

```bash
python -m nginx_http.cli --verbose list https://example.com/files/
```

Or in Python:

```python
import logging
logging.basicConfig(level=logging.DEBUG)

client = HttpNginxDirectoryClient("https://example.com/files/")
```

## Common Patterns

### Selective Download

Download only specific file types:

```python
# Download all PDF files
for dirpath, dirnames, filenames in client.walk("documents/"):
    for filename in filenames:
        if filename.endswith(".pdf"):
            remote_path = f"{dirpath}/{filename}" if dirpath else filename
            local_path = f"./pdfs/{filename}"
            print(f"Downloading {remote_path}")
            client.download(remote_path, local_path)
```

### Download with Progress

Track download progress:

```python
import os

def download_with_progress(client, remote_path, local_path):
    # Get file size
    entries = client.listdir(os.path.dirname(remote_path))
    filename = os.path.basename(remote_path)

    file_entry = next((e for e in entries if e.name == filename), None)
    if not file_entry:
        print(f"File not found: {remote_path}")
        return

    total_size = file_entry.size or 0

    # Download in chunks with progress
    chunk_size = 1024 * 1024  # 1MB chunks
    downloaded = 0

    with open(local_path, 'wb') as f:
        while downloaded < total_size:
            end = min(downloaded + chunk_size - 1, total_size - 1)
            chunk_data = client.fetch_bytes(remote_path, start=downloaded, end=end)
            f.write(chunk_data)
            downloaded += len(chunk_data)

            progress = (downloaded / total_size) * 100
            print(f"Progress: {progress:.1f}% ({downloaded}/{total_size} bytes)", end='\r')

    print(f"\nDownload complete: {local_path}")

# Usage
download_with_progress(client, "large_file.bin", "./large_file.bin")
```

### Listing with Filters

Filter directory listings:

```python
# List only directories
entries = client.listdir("")
dirs_only = [e for e in entries if e.is_dir]
for d in dirs_only:
    print(f"DIR: {d.name}")

# List files larger than 10MB
large_files = [e for e in entries if not e.is_dir and e.size and e.size > 10*1024*1024]
for f in large_files:
    print(f"LARGE: {f.name} ({f.size} bytes)")

# List recently modified files
from datetime import datetime, timedelta
recent = datetime.now() - timedelta(days=7)
recent_files = [e for e in entries if e.modified and e.modified > recent]
for f in recent_files:
    print(f"RECENT: {f.name} ({f.modified})")
```

### Retry Logic

Implement retry logic for unreliable connections:

```python
import time

def download_with_retry(client, remote_path, local_path, max_retries=3):
    for attempt in range(max_retries):
        try:
            client.download(remote_path, local_path, allow_resume=True)
            print(f"Download successful: {local_path}")
            return True
        except Exception as e:
            print(f"Attempt {attempt + 1} failed: {e}")
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt  # Exponential backoff
                print(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                print(f"Failed after {max_retries} attempts")
                return False

# Usage
download_with_retry(client, "data.zip", "./data.zip")
```

### Building File Index

Create a local index of remote files:

```python
import json
from datetime import datetime

def build_index(client, output_file="index.json"):
    index = []

    for dirpath, dirnames, filenames in client.walk(""):
        for filename in filenames:
            full_path = f"{dirpath}/{filename}" if dirpath else filename

            # Get file info
            entries = client.listdir(dirpath or "")
            entry = next((e for e in entries if e.name == filename), None)

            if entry:
                index.append({
                    "path": full_path,
                    "size": entry.size,
                    "modified": entry.modified.isoformat() if entry.modified else None,
                    "indexed_at": datetime.now().isoformat()
                })

    with open(output_file, 'w') as f:
        json.dump(index, f, indent=2)

    print(f"Index created with {len(index)} files")

# Usage
build_index(client)
```

### FUSE Filesystem with Script

Use mounted filesystem in scripts:

```python
#!/usr/bin/env python3
import subprocess
import time
import sys

# Mount filesystem
mountpoint = "/tmp/nginx_mount"
subprocess.run(["mkdir", "-p", mountpoint], check=True)

mount_proc = subprocess.Popen([
    "python", "-m", "nginx_http.cli",
    "mount", "https://example.com/files/", mountpoint
])

# Wait for mount
time.sleep(2)

try:
    # Use mounted files
    with open(f"{mountpoint}/data.txt", 'r') as f:
        data = f.read()
        print(f"Read {len(data)} bytes")

    # Process files
    import os
    for filename in os.listdir(mountpoint):
        print(f"Found: {filename}")

finally:
    # Unmount
    subprocess.run(["fusermount", "-u", mountpoint])
    mount_proc.terminate()
    mount_proc.wait()
```

## Examples

### Example 1: Backup Remote Directory

Complete script to backup a remote directory:

```python
from nginx_http import HttpNginxDirectoryClient
from datetime import datetime
import os

def backup_directory(base_url, remote_dir, backup_root, auth=None):
    """Backup remote directory with timestamped folder."""
    client = HttpNginxDirectoryClient(base_url, auth=auth)

    # Create timestamped backup directory
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = os.path.join(backup_root, f"backup_{timestamp}")
    os.makedirs(backup_dir, exist_ok=True)

    print(f"Starting backup: {remote_dir} -> {backup_dir}")

    # Download with resume support
    try:
        client.download_directory(
            remote_dir,
            backup_dir,
            allow_resume=True
        )
        print(f"Backup complete: {backup_dir}")
        return backup_dir
    except Exception as e:
        print(f"Backup failed: {e}")
        return None

# Usage
backup_directory(
    base_url="https://example.com/files/",
    remote_dir="documents/",
    backup_root="./backups",
    auth=("user", "password")
)
```

**Output:**
```
Starting backup: documents/ -> ./backups/backup_20240315_143022
Backup complete: ./backups/backup_20240315_143022
```

### Example 2: Find Large Files

Script to find and list large files:

```python
from nginx_http import HttpNginxDirectoryClient

def find_large_files(base_url, min_size_mb=100, auth=None):
    """Find files larger than specified size."""
    client = HttpNginxDirectoryClient(base_url, auth=auth)
    min_size_bytes = min_size_mb * 1024 * 1024

    large_files = []

    print(f"Searching for files larger than {min_size_mb}MB...")

    for dirpath, dirnames, filenames in client.walk(""):
        # Get directory listing for size info
        entries = client.listdir(dirpath or "")

        for entry in entries:
            if not entry.is_dir and entry.size and entry.size >= min_size_bytes:
                size_mb = entry.size / (1024 * 1024)
                large_files.append({
                    'path': entry.path,
                    'size_mb': size_mb,
                    'modified': entry.modified
                })

    # Sort by size
    large_files.sort(key=lambda x: x['size_mb'], reverse=True)

    print(f"\nFound {len(large_files)} large files:\n")
    for f in large_files:
        print(f"{f['size_mb']:.1f} MB - {f['path']}")

    return large_files

# Usage
find_large_files("https://example.com/files/", min_size_mb=50)
```

**Output:**
```
Searching for files larger than 50MB...

Found 3 large files:

523.4 MB - videos/conference_2024.mp4
156.2 MB - datasets/training_data.zip
78.9 MB - archive/backup_full.tar.gz
```

### Example 3: Sync Remote Changes

Script to sync only modified files:

```python
from nginx_http import HttpNginxDirectoryClient
import os
import json
from datetime import datetime

def sync_directory(base_url, remote_dir, local_dir, state_file="sync_state.json", auth=None):
    """Sync remote directory, downloading only new/modified files."""
    client = HttpNginxDirectoryClient(base_url, auth=auth)

    # Load previous state
    if os.path.exists(state_file):
        with open(state_file, 'r') as f:
            previous_state = json.load(f)
    else:
        previous_state = {}

    current_state = {}
    downloads = []

    print(f"Syncing {remote_dir} to {local_dir}")

    for dirpath, dirnames, filenames in client.walk(remote_dir):
        # Get entries for modification times
        entries = client.listdir(dirpath or "")

        for entry in entries:
            if entry.is_dir:
                continue

            # Check if file is new or modified
            prev_modified = previous_state.get(entry.path)
            curr_modified = entry.modified.isoformat() if entry.modified else None
            current_state[entry.path] = curr_modified

            if prev_modified != curr_modified:
                # Download file
                rel_path = entry.path
                if remote_dir and rel_path.startswith(remote_dir):
                    rel_path = rel_path[len(remote_dir):]

                local_path = os.path.join(local_dir, rel_path.lstrip('/'))
                os.makedirs(os.path.dirname(local_path), exist_ok=True)

                print(f"  Downloading: {entry.path}")
                client.download(entry.path, local_path)
                downloads.append(entry.path)

    # Save current state
    with open(state_file, 'w') as f:
        json.dump(current_state, f, indent=2)

    print(f"\nSync complete: {len(downloads)} files downloaded")
    return downloads

# Usage
sync_directory(
    base_url="https://example.com/files/",
    remote_dir="documents/",
    local_dir="./sync_documents"
)
```

**Output:**
```
Syncing documents/ to ./sync_documents
  Downloading: documents/report_new.pdf
  Downloading: documents/notes_updated.txt

Sync complete: 2 files downloaded
```

### Example 4: Extract Metadata

Extract and export file metadata:

```python
from nginx_http import HttpNginxDirectoryClient
import csv
from datetime import datetime

def export_metadata(base_url, output_csv="metadata.csv", auth=None):
    """Export file metadata to CSV."""
    client = HttpNginxDirectoryClient(base_url, auth=auth)

    print("Collecting metadata...")

    with open(output_csv, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(['Path', 'Type', 'Size (bytes)', 'Size (MB)', 'Modified'])

        for dirpath, dirnames, filenames in client.walk(""):
            entries = client.listdir(dirpath or "")

            for entry in entries:
                type_str = "directory" if entry.is_dir else "file"
                size_mb = f"{entry.size / (1024*1024):.2f}" if entry.size else ""
                modified_str = entry.modified.isoformat() if entry.modified else ""

                writer.writerow([
                    entry.path,
                    type_str,
                    entry.size or "",
                    size_mb,
                    modified_str
                ])

    print(f"Metadata exported to {output_csv}")

# Usage
export_metadata("https://example.com/files/")
```

**Output file (metadata.csv):**
```csv
Path,Type,Size (bytes),Size (MB),Modified
documents/,directory,,,2024-03-15T10:30:00
documents/report.pdf,file,2048576,1.95,2024-03-14T09:15:00
readme.txt,file,1523,0.00,2024-03-15T09:45:00
data.zip,file,15728640,15.00,2024-03-14T14:22:00
```

### Example 5: Interactive Browser

Simple interactive command-line browser:

```python
from nginx_http import HttpNginxDirectoryClient

def interactive_browser(base_url, auth=None):
    """Interactive command-line file browser."""
    client = HttpNginxDirectoryClient(base_url, auth=auth)
    current_path = ""

    print(f"Connected to: {base_url}")
    print("Commands: ls, cd <dir>, get <file>, pwd, exit\n")

    while True:
        try:
            command = input(f"{current_path or '/'} > ").strip()

            if not command:
                continue

            parts = command.split(maxsplit=1)
            cmd = parts[0].lower()
            arg = parts[1] if len(parts) > 1 else ""

            if cmd == "exit":
                break

            elif cmd == "pwd":
                print(current_path or "/")

            elif cmd == "ls":
                entries = client.listdir(current_path)
                for entry in entries:
                    type_str = "DIR " if entry.is_dir else "FILE"
                    size_str = f"{entry.size:>12}" if entry.size else "           -"
                    print(f"{type_str} {size_str}  {entry.name}")

            elif cmd == "cd":
                if arg == "..":
                    # Go up one level
                    if current_path:
                        current_path = "/".join(current_path.rstrip("/").split("/")[:-1])
                elif arg:
                    # Go to subdirectory
                    new_path = f"{current_path}/{arg}".strip("/")
                    if client.isdir(new_path):
                        current_path = new_path
                    else:
                        print(f"Not a directory: {arg}")

            elif cmd == "get":
                if arg:
                    file_path = f"{current_path}/{arg}".strip("/")
                    print(f"Downloading {arg}...")
                    client.download(file_path, arg)
                    print(f"Downloaded: {arg}")
                else:
                    print("Usage: get <filename>")

            else:
                print(f"Unknown command: {cmd}")

        except KeyboardInterrupt:
            print("\nUse 'exit' to quit")
        except Exception as e:
            print(f"Error: {e}")

# Usage
interactive_browser("https://example.com/files/")
```

**Example session:**
```
Connected to: https://example.com/files/
Commands: ls, cd <dir>, get <file>, pwd, exit

/ > ls
DIR             -  documents
DIR             -  images
FILE         1523  readme.txt
FILE     15728640  data.zip

/ > cd documents
/documents > ls
FILE      2048576  report.pdf
FILE         8192  notes.txt

/documents > get report.pdf
Downloading report.pdf...
Downloaded: report.pdf

/documents > cd ..
/ > pwd
/

/ > exit
```

## Troubleshooting

### Connection Errors

**Problem:** Connection timeout or refused

```
requests.exceptions.ConnectionError: Connection refused
```

**Solutions:**
```python
# Increase timeout
client = HttpNginxDirectoryClient(
    "https://example.com/files/",
    timeout=120.0  # 2 minutes
)

# Check URL is accessible
import requests
response = requests.get("https://example.com/files/")
print(response.status_code)
```

### Authentication Failures

**Problem:** 401 Unauthorized error

```
requests.exceptions.HTTPError: 401 Client Error: Unauthorized
```

**Solutions:**
```python
# Verify credentials
client = HttpNginxDirectoryClient(
    "https://example.com/files/",
    auth=("correct_username", "correct_password")
)

# Check authentication method (must be HTTP Basic Auth)
# Some servers use other authentication methods not supported by this library
```

### SSL Certificate Errors

**Problem:** SSL certificate verification failed

```
requests.exceptions.SSLError: certificate verify failed
```

**Solutions:**
```python
import requests

# Option 1: Provide certificate bundle
session = requests.Session()
session.verify = '/path/to/ca-bundle.crt'
client = HttpNginxDirectoryClient("https://example.com/files/", session=session)

# Option 2: Disable verification (not recommended for production)
session = requests.Session()
session.verify = False
client = HttpNginxDirectoryClient("https://example.com/files/", session=session)
```

### Parsing Errors

**Problem:** Empty directory listing or parsing failure

```
# Returns empty list when directory is not empty
entries = client.listdir("")  # Returns []
```

**Solutions:**
```python
# Check if server uses nginx autoindex format
response = requests.get("https://example.com/files/")
print(response.text)  # Should contain '<table>' and 'Index of'

# This library only supports standard nginx autoindex HTML format
# Custom directory listings or other web servers may not work
```

### FUSE Mount Errors

**Problem:** Cannot mount filesystem

```
fuse: failed to mount: Device or resource busy
```

**Solutions:**
```bash
# Check if mountpoint is already in use
mount | grep /mnt/nginx

# Unmount if necessary
fusermount -u /mnt/nginx

# Ensure mountpoint exists and is empty
mkdir -p /mnt/nginx
ls -la /mnt/nginx  # Should be empty

# Check FUSE is installed
which fusermount

# Install FUSE if missing
sudo apt-get install fuse  # Debian/Ubuntu
sudo yum install fuse      # RedHat/CentOS
```

**Problem:** Permission denied

```
fusermount: option allow_other only allowed if 'user_allow_other' is set in /etc/fuse.conf
```

**Solution:**
```bash
# Edit /etc/fuse.conf (requires root)
sudo nano /etc/fuse.conf

# Uncomment line:
user_allow_other

# Or mount without allow_other option (only mounting user can access)
```

**Problem:** `ImportError: fusepy is required for FUSE filesystem support`

`nginx_http.cli` imports `nginx_http.fuse` at module load time, so `fusepy` must be installed to use any CLI subcommand (only direct Python imports from `nginx_http` work without `fusepy`). Install with `pip install fusepy`.

**Problem:** High memory usage when reading large files over FUSE

`NginxHttpFuse.read()` fetches an entire file via `fetch_bytes()` on first access and stores it in the in-memory `LRUCache` (default limit: 100 MB). For very large files, prefer `download()` or `nginx-http download`, or adjust `--max-cache-size`.

### Resume Download Issues

**Problem:** Resume not working or corrupted file

**Solutions:**
```python
# Ensure server supports HTTP Range requests
import requests
response = requests.head("https://example.com/files/data.zip")
print(response.headers.get('Accept-Ranges'))  # Should be 'bytes'

# If resume fails, delete partial file and restart
import os
if os.path.exists("partial.zip"):
    os.remove("partial.zip")

client.download("data.zip", "partial.zip", allow_resume=True)
```

### Memory Issues with Large Files

**Problem:** Out of memory when using fetch_bytes()

```
MemoryError: Unable to allocate memory
```

**Solutions:**
```python
# Don't use fetch_bytes() for large files
# Use download() instead (streams to disk)
client.download("large_file.bin", "./large_file.bin")

# Or download in chunks
chunk_size = 10 * 1024 * 1024  # 10MB chunks
offset = 0
with open("output.bin", 'wb') as f:
    while True:
        chunk = client.fetch_bytes(
            "large_file.bin",
            start=offset,
            end=offset + chunk_size - 1
        )
        if not chunk:
            break
        f.write(chunk)
        offset += len(chunk)
```

### Common Error Codes

| Code | Meaning | Solution |
|------|---------|----------|
| 401 | Unauthorized | Check authentication credentials |
| 403 | Forbidden | Check access permissions |
| 404 | Not Found | Verify path exists |
| 416 | Range Not Satisfiable | Invalid byte range specified |
| 500 | Server Error | Check server logs or try again later |
| 503 | Service Unavailable | Server temporarily unavailable |

### Debugging

Enable verbose logging to diagnose issues:

```python
import logging

# Enable debug logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Now all HTTP requests and responses will be logged
client = HttpNginxDirectoryClient("https://example.com/files/")
entries = client.listdir("")
```

Or via CLI:

```bash
python -m nginx_http.cli --verbose list https://example.com/files/
```

This will show detailed information about HTTP requests, responses, and parsing operations.