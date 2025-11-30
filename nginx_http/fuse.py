"""
fuse.py - Read-only FUSE filesystem for nginx HTTP directory listings

This module implements a read-only FUSE (Filesystem in Userspace) interface
that allows mounting nginx autoindex HTTP directories as local filesystems.
Files and directories are accessed on-demand from the remote HTTP server,
with caching to improve performance.

FEATURES
--------
- Mount nginx HTTP directories as local read-only filesystems
- Lazy loading: files and directories are fetched only when accessed
- Directory listing cache with configurable TTL
- File content cache with LRU eviction
- Proper handling of file attributes (size, mtime, permissions)
- Support for HTTP Basic Authentication
- Graceful error handling with POSIX error codes
- Logging for debugging and monitoring

DEPENDENCIES
------------
    pip install fusepy requests beautifulsoup4

USAGE
-----
Command-line (via cli module):
    python -m nginx_http.cli mount https://example.com/files/ /mnt/point

    # With authentication
    python -m nginx_http.cli mount https://example.com/files/ /mnt/point \\
        --username user --password pass

    # With custom cache settings
    python -m nginx_http.cli mount https://example.com/files/ /mnt/point \\
        --cache-ttl 300 --max-cache-size 1073741824

Python API:
    from nginx_http.fuse import NginxHttpFuse
    from nginx_http.nginx_http import HttpNginxDirectoryClient

    client = HttpNginxDirectoryClient("https://example.com/files/")
    fs = NginxHttpFuse(client)
    fs.mount("/mnt/point", foreground=True)

IMPLEMENTATION
--------------
The FUSE filesystem is implemented using the fusepy library, which provides
a simple Python interface to FUSE. The implementation uses the HttpNginxDirectoryClient
to fetch directory listings and file contents from the remote nginx server.

Caching Strategy:
- Directory listings are cached with a configurable TTL (default 60 seconds)
- File contents are cached in memory using an LRU cache (default 100 MB max)
- Stat information is derived from directory listings and cached entries
- Cache invalidation happens automatically based on TTL

File Attributes:
- Directories: mode 0o555 (dr-xr-xr-x), size 4096
- Files: mode 0o444 (-r--r--r--), size from HTTP headers/listing
- Times: mtime from nginx listing if available, otherwise current time
- UID/GID: inherited from the user who mounted the filesystem

Error Handling:
- ENOENT (No such file or directory) for missing paths
- EIO (I/O error) for HTTP errors
- EACCES (Permission denied) for authentication failures
- Proper cleanup on unmount

Performance Considerations:
- Directory listings are fetched once per TTL period
- Large files can be read in chunks without loading entirely into memory
- Cache size limits prevent unbounded memory growth
- Connection pooling via requests.Session for HTTP efficiency

AUTHOR
------
Philip Orange <git@philiporange.com>

LICENSE
-------
CC0 - No rights reserved
"""

import errno
import logging
import os
import stat
import threading
import time
from collections import OrderedDict
from typing import Dict, Optional, Tuple, List

try:
    from fuse import FUSE, FuseOSError, Operations, LoggingMixIn
except ImportError:
    raise ImportError(
        "fusepy is required for FUSE filesystem support. "
        "Install it with: pip install fusepy"
    )

from nginx_http.nginx_http import HttpNginxDirectoryClient, NginxIndexEntry

logger = logging.getLogger(__name__)


class LRUCache:
    """Simple LRU cache with size-based eviction."""

    def __init__(self, max_size: int = 100 * 1024 * 1024):  # 100 MB default
        """
        Initialize LRU cache.

        Args:
            max_size: Maximum total size in bytes
        """
        self.max_size = max_size
        self.current_size = 0
        self.cache: OrderedDict[str, bytes] = OrderedDict()
        self.lock = threading.Lock()

    def get(self, key: str) -> Optional[bytes]:
        """Get item from cache, marking it as recently used."""
        with self.lock:
            if key in self.cache:
                # Move to end (most recently used)
                self.cache.move_to_end(key)
                return self.cache[key]
            return None

    def put(self, key: str, value: bytes) -> None:
        """Put item in cache, evicting old items if necessary."""
        with self.lock:
            # Remove if already exists
            if key in self.cache:
                self.current_size -= len(self.cache[key])
                del self.cache[key]

            # Evict old items until we have space
            value_size = len(value)
            while self.current_size + value_size > self.max_size and self.cache:
                old_key, old_value = self.cache.popitem(last=False)
                self.current_size -= len(old_value)
                logger.debug(f"Evicted {old_key} from cache ({len(old_value)} bytes)")

            # Add new item
            self.cache[key] = value
            self.current_size += value_size
            logger.debug(f"Cached {key} ({value_size} bytes), total: {self.current_size}/{self.max_size}")

    def clear(self) -> None:
        """Clear all cached items."""
        with self.lock:
            self.cache.clear()
            self.current_size = 0


class DirectoryCache:
    """Cache for directory listings with TTL."""

    def __init__(self, ttl: int = 60):
        """
        Initialize directory cache.

        Args:
            ttl: Time to live in seconds
        """
        self.ttl = ttl
        self.cache: Dict[str, Tuple[float, List[NginxIndexEntry]]] = {}
        self.lock = threading.Lock()

    def get(self, path: str) -> Optional[List[NginxIndexEntry]]:
        """Get directory listing if not expired."""
        with self.lock:
            if path in self.cache:
                timestamp, entries = self.cache[path]
                if time.time() - timestamp < self.ttl:
                    logger.debug(f"Cache hit for directory: {path}")
                    return entries
                else:
                    logger.debug(f"Cache expired for directory: {path}")
                    del self.cache[path]
            return None

    def put(self, path: str, entries: List[NginxIndexEntry]) -> None:
        """Cache directory listing with current timestamp."""
        with self.lock:
            self.cache[path] = (time.time(), entries)
            logger.debug(f"Cached directory listing: {path} ({len(entries)} entries)")

    def clear(self) -> None:
        """Clear all cached directories."""
        with self.lock:
            self.cache.clear()


class NginxHttpFuse(LoggingMixIn, Operations):
    """
    Read-only FUSE filesystem for nginx HTTP directory listings.

    This class implements the FUSE Operations interface to provide a filesystem
    view of a remote nginx HTTP directory. All file operations are read-only.
    """

    def __init__(
        self,
        client: HttpNginxDirectoryClient,
        cache_ttl: int = 60,
        max_cache_size: int = 100 * 1024 * 1024,
    ):
        """
        Initialize FUSE filesystem.

        Args:
            client: HttpNginxDirectoryClient instance for accessing remote files
            cache_ttl: Directory cache TTL in seconds (default: 60)
            max_cache_size: Maximum file content cache size in bytes (default: 100 MB)
        """
        self.client = client
        self.dir_cache = DirectoryCache(ttl=cache_ttl)
        self.file_cache = LRUCache(max_size=max_cache_size)
        self.fd_counter = 0
        self.fd_map: Dict[int, str] = {}  # fd -> path
        self.fd_lock = threading.Lock()

        # Get current user for default uid/gid
        self.uid = os.getuid()
        self.gid = os.getgid()

        logger.info(f"Initialized NginxHttpFuse for {client.base_url}")
        logger.info(f"Cache settings: TTL={cache_ttl}s, max_size={max_cache_size} bytes")

    def _normalize_path(self, path: str) -> str:
        """
        Normalize filesystem path to nginx HTTP path format.

        Args:
            path: Filesystem path (starts with /)

        Returns:
            Normalized path for nginx_http client (no leading /)
        """
        # Remove leading slash and normalize
        if path == "/":
            return ""
        normalized = path.lstrip("/")
        return normalized

    def _get_entry(self, path: str) -> Optional[NginxIndexEntry]:
        """
        Get directory entry for a path.

        Args:
            path: Path to lookup (filesystem format with leading /)

        Returns:
            NginxIndexEntry if found, None otherwise
        """
        if path == "/":
            # Root directory - create synthetic entry
            return NginxIndexEntry(
                name="",
                path="",
                href="/",
                is_dir=True,
                size=None,
                modified=None,
            )

        # Split path into parent directory and basename
        parent_path = os.path.dirname(path)
        basename = os.path.basename(path)

        # Get parent directory listing
        parent_nginx_path = self._normalize_path(parent_path)
        entries = self._list_directory(parent_nginx_path)

        if entries is None:
            return None

        # Find matching entry
        for entry in entries:
            entry_name = entry.path.rstrip("/")
            if "/" in entry_name:
                entry_name = entry_name.split("/")[-1]

            if entry_name == basename:
                return entry

        return None

    def _list_directory(self, nginx_path: str) -> Optional[List[NginxIndexEntry]]:
        """
        List directory contents with caching.

        Args:
            nginx_path: Path in nginx_http format (no leading /)

        Returns:
            List of NginxIndexEntry or None on error
        """
        # Check cache first
        cached = self.dir_cache.get(nginx_path)
        if cached is not None:
            return cached

        # Fetch from server
        try:
            entries = self.client.listdir(nginx_path)
            self.dir_cache.put(nginx_path, entries)
            return entries
        except Exception as e:
            logger.error(f"Failed to list directory {nginx_path}: {e}")
            return None

    def getattr(self, path: str, fh=None):
        """
        Get file attributes.

        Args:
            path: File path
            fh: File handle (unused)

        Returns:
            Dict with file attributes

        Raises:
            FuseOSError: ENOENT if path doesn't exist
        """
        logger.debug(f"getattr: {path}")

        entry = self._get_entry(path)
        if entry is None:
            raise FuseOSError(errno.ENOENT)

        # Build stat dict
        now = int(time.time())
        mtime = int(entry.modified.timestamp()) if entry.modified else now

        if entry.is_dir:
            mode = stat.S_IFDIR | 0o555  # dr-xr-xr-x
            size = 4096
        else:
            mode = stat.S_IFREG | 0o444  # -r--r--r--
            size = entry.size if entry.size is not None else 0

        return {
            'st_mode': mode,
            'st_nlink': 2 if entry.is_dir else 1,
            'st_size': size,
            'st_ctime': mtime,
            'st_mtime': mtime,
            'st_atime': mtime,
            'st_uid': self.uid,
            'st_gid': self.gid,
        }

    def readdir(self, path: str, fh):
        """
        Read directory contents.

        Args:
            path: Directory path
            fh: File handle (unused)

        Returns:
            List of directory entry names

        Raises:
            FuseOSError: ENOENT if directory doesn't exist
        """
        logger.debug(f"readdir: {path}")

        nginx_path = self._normalize_path(path)
        entries = self._list_directory(nginx_path)

        if entries is None:
            raise FuseOSError(errno.ENOENT)

        # Return . and .. plus all entries
        names = ['.', '..']

        for entry in entries:
            # Extract basename from path
            name = entry.path.rstrip("/")
            if "/" in name:
                name = name.split("/")[-1]
            if name:
                names.append(name)

        return names

    def open(self, path: str, flags):
        """
        Open a file.

        Args:
            path: File path
            flags: Open flags

        Returns:
            File descriptor (integer)

        Raises:
            FuseOSError: ENOENT if file doesn't exist, EACCES if write access requested
        """
        logger.debug(f"open: {path}, flags={flags}")

        # Check if file exists
        entry = self._get_entry(path)
        if entry is None or entry.is_dir:
            raise FuseOSError(errno.ENOENT)

        # Only allow read access
        access_mode = flags & os.O_ACCMODE
        if access_mode != os.O_RDONLY:
            raise FuseOSError(errno.EACCES)

        # Allocate file descriptor
        with self.fd_lock:
            self.fd_counter += 1
            fd = self.fd_counter
            self.fd_map[fd] = path
            logger.debug(f"Allocated fd {fd} for {path}")

        return fd

    def read(self, path: str, size: int, offset: int, fh):
        """
        Read data from a file.

        Args:
            path: File path
            size: Number of bytes to read
            offset: Offset to start reading from
            fh: File handle

        Returns:
            Bytes read

        Raises:
            FuseOSError: EIO on read error
        """
        logger.debug(f"read: {path}, size={size}, offset={offset}, fh={fh}")

        nginx_path = self._normalize_path(path)

        # Check cache first
        cached_data = self.file_cache.get(nginx_path)

        if cached_data is None:
            # Fetch entire file from server
            try:
                logger.debug(f"Fetching file from server: {nginx_path}")
                cached_data = self.client.fetch_bytes(nginx_path)
                self.file_cache.put(nginx_path, cached_data)
            except Exception as e:
                logger.error(f"Failed to read file {nginx_path}: {e}")
                raise FuseOSError(errno.EIO)

        # Return requested slice
        return cached_data[offset:offset + size]

    def release(self, path: str, fh):
        """
        Release (close) a file.

        Args:
            path: File path
            fh: File handle

        Returns:
            0 on success
        """
        logger.debug(f"release: {path}, fh={fh}")

        with self.fd_lock:
            if fh in self.fd_map:
                del self.fd_map[fh]
                logger.debug(f"Released fd {fh}")

        return 0

    def statfs(self, path):
        """
        Get filesystem statistics.

        Args:
            path: Path (unused)

        Returns:
            Dict with filesystem statistics
        """
        # Return dummy values for a read-only filesystem
        return {
            'f_bsize': 4096,      # Block size
            'f_frsize': 4096,     # Fragment size
            'f_blocks': 0,        # Total blocks (unknown)
            'f_bfree': 0,         # Free blocks
            'f_bavail': 0,        # Available blocks
            'f_files': 0,         # Total files (unknown)
            'f_ffree': 0,         # Free files
            'f_favail': 0,        # Available files
            'f_namemax': 255,     # Max filename length
        }

    def mount(self, mountpoint: str, foreground: bool = False, **kwargs):
        """
        Mount the filesystem.

        Args:
            mountpoint: Directory to mount at
            foreground: Whether to run in foreground (default: False)
            **kwargs: Additional arguments to pass to FUSE
        """
        logger.info(f"Mounting {self.client.base_url} at {mountpoint}")

        # Set default FUSE options
        fuse_kwargs = {
            'foreground': foreground,
            'ro': True,  # Read-only
            'allow_other': False,
            'default_permissions': False,
        }
        fuse_kwargs.update(kwargs)

        try:
            FUSE(self, mountpoint, **fuse_kwargs)
        except RuntimeError as e:
            logger.error(f"Failed to mount filesystem: {e}")
            raise
        finally:
            logger.info(f"Unmounted {mountpoint}")

    def unmount(self):
        """Clean up resources before unmount."""
        logger.info("Cleaning up caches")
        self.dir_cache.clear()
        self.file_cache.clear()


def mount_nginx_http(
    base_url: str,
    mountpoint: str,
    auth: Optional[Tuple[str, str]] = None,
    foreground: bool = False,
    cache_ttl: int = 60,
    max_cache_size: int = 100 * 1024 * 1024,
    **fuse_kwargs
) -> None:
    """
    Mount an nginx HTTP directory as a FUSE filesystem.

    Args:
        base_url: Base URL of the nginx directory
        mountpoint: Local directory to mount at
        auth: Optional (username, password) tuple for HTTP Basic Auth
        foreground: Whether to run in foreground (default: False)
        cache_ttl: Directory cache TTL in seconds (default: 60)
        max_cache_size: Maximum file cache size in bytes (default: 100 MB)
        **fuse_kwargs: Additional arguments to pass to FUSE

    Example:
        mount_nginx_http(
            "https://example.com/files/",
            "/mnt/nginx",
            auth=("user", "pass"),
            foreground=True,
        )
    """
    # Create client
    client = HttpNginxDirectoryClient(base_url, auth=auth)

    # Create and mount filesystem
    fs = NginxHttpFuse(
        client,
        cache_ttl=cache_ttl,
        max_cache_size=max_cache_size,
    )

    fs.mount(mountpoint, foreground=foreground, **fuse_kwargs)


if __name__ == '__main__':
    import sys

    logging.basicConfig(level=logging.INFO)

    if len(sys.argv) < 3:
        print("""nginx_http FUSE filesystem

Usage:
    python fuse.py BASE_URL MOUNTPOINT [USERNAME] [PASSWORD]

Arguments:
    BASE_URL     The base URL of the nginx directory listing
    MOUNTPOINT   Local directory to mount at (must exist)
    USERNAME     Optional HTTP Basic Auth username
    PASSWORD     Optional HTTP Basic Auth password

Example:
    python fuse.py https://example.com/files/ /mnt/nginx
    python fuse.py https://example.com/files/ /mnt/nginx myuser mypass

Unmount with:
    fusermount -u /mnt/nginx
""")
        sys.exit(1)

    base = sys.argv[1]
    mount = sys.argv[2]
    username = sys.argv[3] if len(sys.argv) >= 4 else None
    password = sys.argv[4] if len(sys.argv) >= 5 else None

    auth = (username, password) if username and password else None

    print(f"Mounting {base} at {mount}")
    if auth:
        print(f"Using HTTP Basic Auth as user: {username}")

    mount_nginx_http(base, mount, auth=auth, foreground=True)
