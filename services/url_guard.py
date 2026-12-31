"""SSRF guard: refuse to fetch URLs that resolve to non-public addresses.

The crawler runs on the server (inside Docker, next to the API). Without this
check a user-supplied URL could reach loopback, private networks, the Docker
service names (e.g. http://api:8000) or cloud metadata endpoints.
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlsplit

import requests


class UnsafeURLError(requests.exceptions.RequestException):
    """Raised when a URL is not allowed to be fetched. Subclasses RequestException
    so crawl loops that already handle request errors record it instead of crashing."""


def _is_public(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def assert_public_url(url: str) -> tuple[str, int, str]:
    """Validate url and return (host, port, ip) to connect to.

    Raises UnsafeURLError unless url is http(s) and every resolved address is public.
    The caller must connect to the returned ip (see crawler.engine._PinnedAdapter), not
    resolve the hostname again, otherwise DNS rebinding can swap in an internal address
    between this check and the connection.
    """
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise UnsafeURLError("فقط آدرس‌های http و https مجاز هستند.")
    host = parts.hostname
    if not host:
        raise UnsafeURLError("آدرس خزش نامعتبر است.")
    port = parts.port or (443 if parts.scheme == "https" else 80)
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror as e:
        raise UnsafeURLError(f"نام دامنه پیدا نشد: {host}") from e
    chosen: str | None = None
    for info in infos:
        raw = str(info[4][0]).split("%", 1)[0]
        try:
            ip = ipaddress.ip_address(raw)
        except ValueError:
            continue
        if not _is_public(ip):
            raise UnsafeURLError(
                f"آدرس {host} به یک شبکه داخلی/محلی اشاره می‌کند و خزش نمی‌شود."
            )
        if chosen is None:
            chosen = raw
    if chosen is None:
        raise UnsafeURLError(f"نشانی معتبری برای {host} پیدا نشد.")
    return host, port, chosen
