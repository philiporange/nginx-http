"""
cli.py - Command-line interface for nginx_http

This module provides a comprehensive command-line interface for interacting with
nginx-style HTTP directory listings. It wraps the HttpNginxDirectoryClient class
to provide an easy-to-use CLI tool for listing, browsing, and downloading files
and directories from nginx autoindex pages.

FEATURES
--------
- List directory contents with formatted output
- Recursively walk and display directory trees
- Download individual files with progress indication
- Download entire directory structures with resume support
- Check file/directory existence
- Support for HTTP Basic Authentication
- Configurable output formats (table, json, simple)
- Verbose logging for debugging
- Resume support for interrupted downloads
- Byte-range downloads for partial file retrieval
- Mount as read-only FUSE filesystem

COMMAND-LINE USAGE
------------------
List directory contents:
    python -m nginx_http.cli list BASE_URL [PATH]
    python -m nginx_http.cli list https://example.com/files/
    python -m nginx_http.cli list https://example.com/files/ subdir/

Download a file:
    python -m nginx_http.cli download BASE_URL REMOTE_PATH [LOCAL_PATH]
    python -m nginx_http.cli download https://example.com/files/ data.zip
    python -m nginx_http.cli download https://example.com/files/ data.zip ./local.zip

Download a directory:
    python -m nginx_http.cli download-dir BASE_URL REMOTE_DIR [LOCAL_DIR]
    python -m nginx_http.cli download-dir https://example.com/files/ audiobooks/
    python -m nginx_http.cli download-dir https://example.com/files/ audiobooks/ ./local/

Walk directory tree:
    python -m nginx_http.cli walk BASE_URL [PATH]
    python -m nginx_http.cli walk https://example.com/files/

Check existence:
    python -m nginx_http.cli exists BASE_URL PATH
    python -m nginx_http.cli exists https://example.com/files/ data.zip

Mount as FUSE filesystem:
    python -m nginx_http.cli mount BASE_URL MOUNTPOINT
    python -m nginx_http.cli mount https://example.com/files/ /mnt/nginx
    python -m nginx_http.cli mount https://example.com/files/ /mnt/nginx --foreground

Authentication:
    All commands support --username and --password for HTTP Basic Auth:
    python -m nginx_http.cli list https://example.com/files/ --username user --password pass

Output formats:
    Use --format to control output (table, json, simple):
    python -m nginx_http.cli list https://example.com/files/ --format json

Resume downloads:
    python -m nginx_http.cli download BASE_URL REMOTE --resume

Byte-range downloads:
    python -m nginx_http.cli download BASE_URL REMOTE LOCAL --start 0 --end 1048575

Verbose mode:
    python -m nginx_http.cli --verbose list https://example.com/files/

EXAMPLES
--------
# List public directory in table format
python -m nginx_http.cli list https://example.com/files/

# List with authentication and JSON output
python -m nginx_http.cli list https://secure.example.com/files/ \\
    --username myuser --password mypass --format json

# Download a file with resume support
python -m nginx_http.cli download https://example.com/files/ large.zip \\
    --resume

# Download entire directory structure
python -m nginx_http.cli download-dir https://example.com/files/ audiobooks/ \\
    ./local_audiobooks --resume

# Walk directory tree with authentication
python -m nginx_http.cli walk https://example.com/files/ \\
    --username user --password pass

# Download first 1MB of a file
python -m nginx_http.cli download https://example.com/files/ data.bin local.bin \\
    --start 0 --end 1048575

# Check if a file exists
python -m nginx_http.cli exists https://example.com/files/ config.json

# Mount as FUSE filesystem
python -m nginx_http.cli mount https://example.com/files/ /mnt/nginx \\
    --username user --password pass --foreground

IMPLEMENTATION
--------------
The CLI uses argparse to parse command-line arguments and delegates to the
HttpNginxDirectoryClient class for all HTTP operations. It provides formatting
helpers for displaying results in various formats (table, JSON, simple text).

Progress indication is provided for downloads using a simple callback mechanism
that displays download progress to stderr.

Authentication credentials can be provided via command-line arguments or
environment variables (NGINX_HTTP_USERNAME, NGINX_HTTP_PASSWORD).

AUTHOR
------
Philip Orange <git@philiporange.com>

LICENSE
-------
CC0 - No rights reserved
"""

import argparse
import json
import logging
import os
import sys
from typing import Optional, Tuple

from nginx_http.nginx_http import HttpNginxDirectoryClient, NginxIndexEntry
from nginx_http.fuse import mount_nginx_http


def setup_logging(verbose: bool = False) -> None:
    """Configure logging based on verbosity level."""
    level = logging.DEBUG if verbose else logging.WARNING
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )


def get_auth(args: argparse.Namespace) -> Optional[Tuple[str, str]]:
    """
    Get authentication credentials from args or environment.

    Args:
        args: Parsed command-line arguments

    Returns:
        Tuple of (username, password) or None if not provided
    """
    username = args.username or os.environ.get('NGINX_HTTP_USERNAME')
    password = args.password or os.environ.get('NGINX_HTTP_PASSWORD')

    if username and password:
        return (username, password)
    return None


def format_size(size: Optional[int]) -> str:
    """Format file size in human-readable form."""
    if size is None:
        return "-"

    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024.0:
            return f"{size:.1f}{unit}"
        size /= 1024.0
    return f"{size:.1f}PB"


def format_entry_table(entry: NginxIndexEntry) -> str:
    """Format a directory entry as a table row."""
    typ = "DIR" if entry.is_dir else "FILE"
    size_str = entry.raw_size or format_size(entry.size)
    mod_str = entry.raw_modified or "-"
    return f"{typ:<5} {entry.path:<60} {size_str:<10} {mod_str:<20}"


def format_entry_simple(entry: NginxIndexEntry) -> str:
    """Format a directory entry as simple text."""
    return f"{entry.path}{'/' if entry.is_dir else ''}"


def format_entry_json(entry: NginxIndexEntry) -> dict:
    """Format a directory entry as JSON-serializable dict."""
    return {
        "name": entry.name,
        "path": entry.path,
        "is_dir": entry.is_dir,
        "size": entry.size,
        "modified": entry.modified.isoformat() if entry.modified else None,
        "raw_size": entry.raw_size,
        "raw_modified": entry.raw_modified,
    }


def cmd_list(args: argparse.Namespace) -> int:
    """
    List directory contents.

    Args:
        args: Parsed arguments containing base_url, path, auth, format

    Returns:
        Exit code (0 for success)
    """
    auth = get_auth(args)
    client = HttpNginxDirectoryClient(args.base_url, auth=auth)

    try:
        entries = client.listdir(args.path)

        if args.format == 'json':
            output = [format_entry_json(e) for e in entries]
            print(json.dumps(output, indent=2))
        elif args.format == 'simple':
            for entry in entries:
                print(format_entry_simple(entry))
        else:  # table format
            print(f"{'TYPE':<5} {'PATH':<60} {'SIZE':<10} {'MODIFIED':<20}")
            print("-" * 95)
            for entry in entries:
                print(format_entry_table(entry))

        return 0
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def cmd_walk(args: argparse.Namespace) -> int:
    """
    Walk directory tree recursively.

    Args:
        args: Parsed arguments containing base_url, path, auth

    Returns:
        Exit code (0 for success)
    """
    auth = get_auth(args)
    client = HttpNginxDirectoryClient(args.base_url, auth=auth)

    try:
        for dirpath, dirnames, filenames in client.walk(args.path):
            print(f"\nDirectory: {dirpath or '(root)'}")

            if dirnames:
                print("  Subdirectories:")
                for dirname in sorted(dirnames):
                    print(f"    {dirname}/")

            if filenames:
                print("  Files:")
                for filename in sorted(filenames):
                    print(f"    {filename}")

        return 0
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def cmd_download(args: argparse.Namespace) -> int:
    """
    Download a file.

    Args:
        args: Parsed arguments containing base_url, remote_path, local_path, etc.

    Returns:
        Exit code (0 for success)
    """
    auth = get_auth(args)
    client = HttpNginxDirectoryClient(args.base_url, auth=auth)

    local_path = args.local_path
    if not local_path:
        # Use basename of remote path
        import posixpath
        from nginx_http.nginx_http import _normalize_file_path
        normalized = _normalize_file_path(args.remote_path)
        local_path = posixpath.basename(normalized) or "download.bin"

    try:
        print(f"Downloading {args.remote_path} -> {local_path}", file=sys.stderr)

        if args.start is not None or args.end is not None:
            print(f"Byte range: {args.start or 0}-{args.end or 'end'}", file=sys.stderr)

        client.download(
            args.remote_path,
            local_path,
            start=args.start,
            end=args.end,
            allow_resume=args.resume,
        )

        print(f"Download complete: {local_path}", file=sys.stderr)
        return 0
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def cmd_download_dir(args: argparse.Namespace) -> int:
    """
    Download entire directory recursively.

    Args:
        args: Parsed arguments containing base_url, remote_dir, local_dir

    Returns:
        Exit code (0 for success)
    """
    auth = get_auth(args)
    client = HttpNginxDirectoryClient(args.base_url, auth=auth)

    local_dir = args.local_dir
    if not local_dir:
        # Use basename of remote directory
        import posixpath
        from nginx_http.nginx_http import _normalize_dir_path
        normalized = _normalize_dir_path(args.remote_dir)
        local_dir = posixpath.basename(normalized.rstrip("/")) or "download_dir"

    try:
        print(f"Downloading directory {args.remote_dir} -> {local_dir}", file=sys.stderr)
        print("This will mirror the entire remote directory structure locally.", file=sys.stderr)

        client.download_directory(
            args.remote_dir,
            local_dir,
            allow_resume=args.resume,
        )

        print(f"Directory download complete: {local_dir}", file=sys.stderr)
        return 0
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def cmd_exists(args: argparse.Namespace) -> int:
    """
    Check if a path exists.

    Args:
        args: Parsed arguments containing base_url, path, auth

    Returns:
        Exit code (0 if exists, 1 if not)
    """
    auth = get_auth(args)
    client = HttpNginxDirectoryClient(args.base_url, auth=auth)

    try:
        exists = client.exists(args.path)

        if exists:
            print(f"EXISTS: {args.path}")
            return 0
        else:
            print(f"NOT FOUND: {args.path}")
            return 1
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def cmd_mount(args: argparse.Namespace) -> int:
    """
    Mount nginx HTTP directory as FUSE filesystem.

    Args:
        args: Parsed arguments containing base_url, mountpoint, auth, etc.

    Returns:
        Exit code (0 for success)
    """
    # Check if mountpoint exists
    if not os.path.isdir(args.mountpoint):
        print(f"Error: Mountpoint does not exist: {args.mountpoint}", file=sys.stderr)
        print("Create the directory first with: mkdir -p {args.mountpoint}", file=sys.stderr)
        return 1

    auth = get_auth(args)

    try:
        print(f"Mounting {args.base_url} at {args.mountpoint}", file=sys.stderr)
        if auth:
            print(f"Using HTTP Basic Auth as user: {auth[0]}", file=sys.stderr)

        print(f"Cache settings: TTL={args.cache_ttl}s, max_size={args.max_cache_size} bytes", file=sys.stderr)

        if args.foreground:
            print("Running in foreground mode (Ctrl+C to unmount)", file=sys.stderr)
        else:
            print("Running in background mode", file=sys.stderr)
            print(f"Unmount with: fusermount -u {args.mountpoint}", file=sys.stderr)

        print("Mounting...", file=sys.stderr)

        mount_nginx_http(
            args.base_url,
            args.mountpoint,
            auth=auth,
            foreground=args.foreground,
            cache_ttl=args.cache_ttl,
            max_cache_size=args.max_cache_size,
        )

        return 0
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def create_parser() -> argparse.ArgumentParser:
    """
    Create and configure the argument parser.

    Returns:
        Configured ArgumentParser instance
    """
    parser = argparse.ArgumentParser(
        description="Command-line interface for nginx HTTP directory listings",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # List directory
  %(prog)s list https://example.com/files/

  # Download file with resume
  %(prog)s download https://example.com/files/ data.zip --resume

  # Download directory
  %(prog)s download-dir https://example.com/files/ audiobooks/ ./local/

  # With authentication
  %(prog)s list https://example.com/files/ --username user --password pass

  # JSON output
  %(prog)s list https://example.com/files/ --format json
        """
    )

    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose logging'
    )

    parser.add_argument(
        '--username', '-u',
        help='HTTP Basic Auth username (or set NGINX_HTTP_USERNAME env var)'
    )

    parser.add_argument(
        '--password', '-p',
        help='HTTP Basic Auth password (or set NGINX_HTTP_PASSWORD env var)'
    )

    subparsers = parser.add_subparsers(dest='command', help='Command to execute')

    # List command
    list_parser = subparsers.add_parser('list', help='List directory contents')
    list_parser.add_argument('base_url', help='Base URL of nginx directory')
    list_parser.add_argument('path', nargs='?', default='', help='Path to list (default: root)')
    list_parser.add_argument(
        '--format', '-f',
        choices=['table', 'json', 'simple'],
        default='table',
        help='Output format (default: table)'
    )

    # Walk command
    walk_parser = subparsers.add_parser('walk', help='Walk directory tree recursively')
    walk_parser.add_argument('base_url', help='Base URL of nginx directory')
    walk_parser.add_argument('path', nargs='?', default='', help='Starting path (default: root)')

    # Download command
    download_parser = subparsers.add_parser('download', help='Download a file')
    download_parser.add_argument('base_url', help='Base URL of nginx directory')
    download_parser.add_argument('remote_path', help='Remote file path')
    download_parser.add_argument('local_path', nargs='?', help='Local file path (default: basename of remote)')
    download_parser.add_argument('--resume', action='store_true', help='Resume partial download')
    download_parser.add_argument('--start', type=int, help='Starting byte offset')
    download_parser.add_argument('--end', type=int, help='Ending byte offset')

    # Download directory command
    download_dir_parser = subparsers.add_parser('download-dir', help='Download entire directory')
    download_dir_parser.add_argument('base_url', help='Base URL of nginx directory')
    download_dir_parser.add_argument('remote_dir', help='Remote directory path')
    download_dir_parser.add_argument('local_dir', nargs='?', help='Local directory path (default: basename of remote)')
    download_dir_parser.add_argument('--resume', action='store_true', help='Resume partial downloads')

    # Exists command
    exists_parser = subparsers.add_parser('exists', help='Check if path exists')
    exists_parser.add_argument('base_url', help='Base URL of nginx directory')
    exists_parser.add_argument('path', help='Path to check')

    # Mount command
    mount_parser = subparsers.add_parser('mount', help='Mount as FUSE filesystem (requires fusepy)')
    mount_parser.add_argument('base_url', help='Base URL of nginx directory')
    mount_parser.add_argument('mountpoint', help='Local directory to mount at (must exist)')
    mount_parser.add_argument('--foreground', '-f', action='store_true', help='Run in foreground (default: background)')
    mount_parser.add_argument('--cache-ttl', type=int, default=60, help='Directory cache TTL in seconds (default: 60)')
    mount_parser.add_argument('--max-cache-size', type=int, default=100*1024*1024, help='Max file cache size in bytes (default: 100MB)')

    return parser


def main() -> int:
    """
    Main entry point for the CLI.

    Returns:
        Exit code (0 for success, non-zero for error)
    """
    parser = create_parser()
    args = parser.parse_args()

    setup_logging(args.verbose)

    if not args.command:
        parser.print_help()
        return 1

    # Dispatch to command handlers
    commands = {
        'list': cmd_list,
        'walk': cmd_walk,
        'download': cmd_download,
        'download-dir': cmd_download_dir,
        'exists': cmd_exists,
        'mount': cmd_mount,
    }

    handler = commands.get(args.command)
    if handler:
        return handler(args)
    else:
        print(f"Unknown command: {args.command}", file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
