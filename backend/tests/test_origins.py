"""Origin allowlist.

The rules being tested are the ones that decide whether a customer's site may
talk to their own tenant: exact match by default, wildcard only when the tenant
explicitly opted in, and no inference in either direction.
"""

from __future__ import annotations

import uuid

import pytest

from app.models.tenant import TenantDomain
from app.services.tenants import host_matches, normalise_origin, origin_allowed


def _domain(
    origin: str, *, wildcard: bool = False, widget: bool = True, admin: bool = False
) -> TenantDomain:
    return TenantDomain(
        id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        origin=origin,
        is_widget_origin=widget,
        is_admin_origin=admin,
        allow_wildcard=wildcard,
    )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://shop.example.com", "https://shop.example.com"),
        ("https://Shop.Example.COM", "https://shop.example.com"),
        ("https://shop.example.com/", "https://shop.example.com"),
        ("https://shop.example.com:443", "https://shop.example.com"),
        ("http://localhost:3000", "http://localhost:3000"),
        ("http://localhost:80", "http://localhost"),
        ("https://shop.example.com:8443", "https://shop.example.com:8443"),
    ],
)
def test_normalise_origin(raw: str, expected: str) -> None:
    """Hosts are case-insensitive, default ports and trailing slashes are noise.

    A mismatch here rejects legitimate browser traffic, so it has to be lenient
    about the ways browsers disagree.
    """
    assert normalise_origin(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["", "   ", "not-a-url", "ftp://shop.example.com", "//shop.example.com"],
)
def test_normalise_origin_rejects_junk(raw: str) -> None:
    assert normalise_origin(raw) is None


def test_exact_origin_matches() -> None:
    assert host_matches("https://shop.example.com", "https://shop.example.com")


def test_different_origin_does_not_match() -> None:
    assert not host_matches("https://shop.example.com", "https://evil.example.com")


def test_prefix_lookalike_does_not_match() -> None:
    """`notshop.example.com` must not match `shop.example.com`.

    Without the dot boundary this is a subdomain-takeover-shaped hole.
    """
    assert not host_matches("https://shop.example.com", "https://notshop.example.com")


def test_wildcard_matches_subdomain() -> None:
    assert host_matches("https://*.example.com", "https://www.example.com")


def test_wildcard_does_not_match_apex() -> None:
    """`*.example.com` means subdomains only; the apex must be listed separately."""
    assert not host_matches("https://*.example.com", "https://example.com")


def test_wildcard_requires_the_dot() -> None:
    assert not host_matches("https://*.example.com", "https://badexample.com")


def test_scheme_still_matters_under_a_wildcard() -> None:
    assert not host_matches("https://*.example.com", "http://www.example.com")


def test_origin_allowed_exact_match() -> None:
    domains = [_domain("https://shop.example.com")]
    assert origin_allowed(domains, "https://shop.example.com", require_widget_origin=True)
    assert not origin_allowed(domains, "https://other.example.com", require_widget_origin=True)


def test_origin_allowed_ignores_non_widget_domains_for_the_widget() -> None:
    """One allowlist per surface: an admin origin is not a widget origin."""
    domains = [_domain("https://admin.example.com", widget=False, admin=True)]
    assert not origin_allowed(domains, "https://admin.example.com", require_widget_origin=True)
    assert origin_allowed(domains, "https://admin.example.com", require_widget_origin=False)


def test_origin_allowed_respects_wildcard_opt_in() -> None:
    without = [_domain("https://shop.example.com")]
    with_wildcard = [_domain("https://*.example.com", wildcard=True)]

    assert not origin_allowed(without, "https://www.example.com", require_widget_origin=True)
    assert origin_allowed(with_wildcard, "https://www.example.com", require_widget_origin=True)


def test_wildcard_pattern_needs_the_flag_not_just_the_stored_origin() -> None:
    """A `*.` in the stored origin is not permission on its own.

    Otherwise `allow_wildcard` would be a comment in the schema rather than a
    control, and a row created by an older code path or by hand would quietly
    widen to every subdomain.
    """
    domains = [_domain("https://*.example.com", wildcard=False)]
    assert not origin_allowed(domains, "https://www.example.com", require_widget_origin=True)
    # The literal string still matches itself, since that is an exact match.
    assert host_matches("https://*.example.com", "https://*.example.com", allow_wildcard=False)


def test_wildcard_flag_still_allows_the_exact_origin() -> None:
    """Opting in to wildcards must not stop the tenant's own origin matching."""
    domains = [_domain("https://*.example.com", wildcard=True)]
    assert origin_allowed(domains, "https://example.com", require_widget_origin=True) is False
    assert host_matches("https://*.example.com", "https://*.example.com", allow_wildcard=False)


def test_missing_origin_is_allowed() -> None:
    """Non-browser clients send no Origin.

    The API key is still required, so this is not an open door.
    """
    domains = [_domain("https://shop.example.com")]
    assert origin_allowed(domains, None, require_widget_origin=True)


def test_no_domains_means_no_origins_match() -> None:
    """A tenant with nothing registered accepts only origin-less clients."""
    assert not origin_allowed([], "https://shop.example.com", require_widget_origin=True)
