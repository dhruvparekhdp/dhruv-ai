"""One outbound HTTP guard.

Every caller that opens a socket goes through here, except the adapter client,
which pins its base URL with `pin_base_url` and then keeps its own retry loop.
A hostname is resolved once per hop and the connection uses that address, so a
DNS record that changes mid-request cannot swap in a private target.
"""

from __future__ import annotations

import ipaddress
import os
import socket
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx

Resolver = Callable[[str, int], list[str]]

_CGNAT = ipaddress.ip_network("100.64.0.0/10")
_ULA = ipaddress.ip_network("fc00::/7")
_NAT64 = ipaddress.ip_network("64:ff9b::/96")
_METADATA = {"metadata.google.internal", "metadata.google.com"}
_REDIRECTS = {301, 302, 303, 307, 308}
_MAX_HOPS = 5


class NetGuardError(Exception):
    """The URL is not a public http(s) target."""


@dataclass(frozen=True)
class PinnedURL:
    """A base URL safe to hand to a client, plus the name TLS should present."""

    base_url: str
    sni_hostname: str = ""


def allowlist() -> set[tuple[str, int]]:
    """Owner-approved `host:port` entries. Blank means there are none."""
    found: set[tuple[str, int]] = set()
    for item in os.environ.get("JARVIS_NET_ALLOW", "").split(","):
        text = item.strip()
        if not text or ":" not in text:
            continue
        host, _, port_text = text.rpartition(":")
        host = host.strip().strip("[]").lower()
        try:
            port = int(port_text)
        except ValueError:
            continue
        if host and 0 < port < 65536:
            found.add((host, port))
    return found


def _blocked_ip(value: str) -> str:
    try:
        addr = ipaddress.ip_address(value)
    except ValueError:
        return "not an IP address"
    if addr.version == 6 and addr in _NAT64:
        # Tailscale/DNS64 synthesizes 64:ff9b::/96 around an IPv4 address.
        # Validate the embedded IPv4 target so private/loopback/CGNAT stay blocked.
        embedded_v4 = ipaddress.IPv4Address(int(addr) & 0xFFFFFFFF)
        return _blocked_ip(str(embedded_v4))
    if addr.is_loopback or addr.is_private or addr.is_link_local or addr.is_multicast:
        return f"{value} is not a public address"
    if addr.is_unspecified or addr.is_reserved:
        return f"{value} is not a public address"
    if addr.version == 4 and addr in _CGNAT:
        return f"{value} is in the carrier-grade NAT range"
    if addr.version == 6 and addr in _ULA:
        return f"{value} is a unique-local address"
    return ""


def _default_resolver(host: str, port: int) -> list[str]:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise NetGuardError(f"could not resolve {host}") from exc
    found: list[str] = []
    for info in infos:
        address = str(info[4][0])
        if address not in found:
            found.append(address)
    return found


def _split(url: str) -> tuple[str, str, int, str, str]:
    parsed = urlsplit(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise NetGuardError("only http and https URLs are allowed")
    if parsed.username or parsed.password:
        raise NetGuardError("URLs must not carry credentials")
    host = parsed.hostname.lower()
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    return parsed.scheme, host, port, parsed.path or "/", parsed.query


def pin_base_url(url: str, *, resolver: Resolver | None = None) -> PinnedURL:
    """Resolve `url` once and return a base URL pinned to that address."""
    scheme, host, port, _path, _query = _split(url)
    pinned_host, sni = _pin_host(host, port, resolver or _default_resolver)
    netloc = pinned_host if ":" not in pinned_host else f"[{pinned_host}]"
    if not ((scheme == "https" and port == 443) or (scheme == "http" and port == 80)):
        netloc = f"{netloc}:{port}"
    return PinnedURL(base_url=f"{scheme}://{netloc}", sni_hostname=sni)


def _pin_host(host: str, port: int, resolver: Resolver) -> tuple[str, str]:
    if (host, port) in allowlist():
        return host, ""
    if host in _METADATA or host.endswith((".local", ".internal")):
        raise NetGuardError(f"{host} is not a public host")
    literal = _blocked_ip(host)
    if not literal and _looks_like_ip(host):
        return host, ""
    if literal and _looks_like_ip(host):
        raise NetGuardError(literal)
    addresses = resolver(host, port)
    if not addresses:
        raise NetGuardError(f"could not resolve {host}")
    for address in addresses:
        reason = _blocked_ip(address)
        if reason:
            raise NetGuardError(reason)
    return addresses[0], host


def _looks_like_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def _request_url(scheme: str, host: str, port: int, path: str, query: str) -> tuple[str, dict[str, str]]:
    netloc = host if ":" not in host else f"[{host}]"
    if not ((scheme == "https" and port == 443) or (scheme == "http" and port == 80)):
        netloc = f"{netloc}:{port}"
    return urlunsplit((scheme, netloc, path, query, "")), {}


def open_client(
    *,
    timeout_seconds: float,
    follow_redirects: bool = False,
    trust_env: bool = False,
    transport: httpx.BaseTransport | None = None,
) -> httpx.AsyncClient:
    """Construct a client. Callers still have to pin the address themselves."""
    return httpx.AsyncClient(
        timeout=timeout_seconds,
        follow_redirects=follow_redirects,
        trust_env=trust_env,
        transport=transport,  # type: ignore[arg-type]
    )


async def request(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    params: dict[str, str] | None = None,
    json: Any = None,
    timeout_seconds: float = 15,
    transport: httpx.BaseTransport | None = None,
    resolver: Resolver | None = None,
) -> httpx.Response:
    """Perform one request, re-checking every redirect against the guard."""
    current = url
    verb = method.upper()
    body = json
    resolve = resolver or _default_resolver
    for _hop in range(_MAX_HOPS):
        scheme, host, port, path, query = _split(current)
        pinned, sni = _pin_host(host, port, resolve)
        target, extra = _request_url(scheme, pinned, port, path, query)
        sent = dict(headers or {})
        sent.update(extra)
        if sni:
            sent.setdefault("Host", host if port in {80, 443} else f"{host}:{port}")
        extensions = {"sni_hostname": sni} if sni else None
        async with open_client(
            timeout_seconds=timeout_seconds,
            transport=transport,
        ) as client:
            response = await client.request(
                verb, target, headers=sent, params=params, json=body, extensions=extensions
            )
        if response.status_code not in _REDIRECTS:
            return response
        location = response.headers.get("location")
        if not location:
            raise NetGuardError("redirect had no location")
        current = urljoin(current, location)
        if response.status_code in {301, 302, 303}:
            verb = "GET"
            body = None
        params = None
    raise NetGuardError("too many redirects")
