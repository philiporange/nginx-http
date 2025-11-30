"""
nginx_http - HTTP client for nginx-style directory listings

This package provides tools for browsing and downloading from nginx autoindex pages.
"""

from nginx_http.nginx_http import (
    HttpNginxDirectoryClient,
    NginxIndexEntry,
    parse_nginx_index_html,
)

__all__ = [
    'HttpNginxDirectoryClient',
    'NginxIndexEntry',
    'parse_nginx_index_html',
]

__version__ = '0.1.0'
__author__ = 'Philip Orange <git@philiporange.com>'
__license__ = 'CC0'
