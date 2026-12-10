"""Validation primitives for owner-supplied local Bridge TLS material.

This module deliberately performs no key generation, network access, logging,
or filesystem writes. Lifecycle orchestration owns secure staging and activation.
"""
from __future__ import annotations

import hashlib
import ipaddress
from dataclasses import dataclass
from datetime import datetime, timezone

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.serialization import load_pem_private_key


_MAX_CERTIFICATE_BYTES = 256 * 1024
_MAX_PRIVATE_KEY_BYTES = 256 * 1024


@dataclass(frozen=True, slots=True)
class ValidatedCertificate:
    """Non-secret metadata for a validated certificate/key pair."""

    sha256_fingerprint: str
    not_valid_before: datetime
    not_valid_after: datetime
    subject: str


def validate_certificate_pair(
    certificate_pem: bytes,
    private_key_pem: bytes,
    bind_host: str,
    *,
    now: datetime | None = None,
) -> ValidatedCertificate:
    """Validate owner-supplied PEM, key correspondence, validity and SAN.

    The private key is never returned, persisted, or included in an exception.
    SAN matching is exact: no CN fallback and no wildcard expansion.
    """
    if not isinstance(certificate_pem, bytes) or not certificate_pem:
        raise ValueError("TLS certificate PEM is required")
    if not isinstance(private_key_pem, bytes) or not private_key_pem:
        raise ValueError("TLS private-key PEM is required")
    if len(certificate_pem) > _MAX_CERTIFICATE_BYTES:
        raise ValueError("TLS certificate PEM exceeds the size limit")
    if len(private_key_pem) > _MAX_PRIVATE_KEY_BYTES:
        raise ValueError("TLS private-key PEM exceeds the size limit")
    if not isinstance(bind_host, str) or not bind_host or bind_host.strip() != bind_host:
        raise ValueError("Bridge bind host is invalid")

    try:
        certificate = x509.load_pem_x509_certificate(certificate_pem)
        private_key = load_pem_private_key(private_key_pem, password=None)
        certificate_public_key = certificate.public_key().public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        private_public_key = private_key.public_key().public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        san = certificate.extensions.get_extension_for_class(
            x509.SubjectAlternativeName
        ).value
    except (ValueError, TypeError, x509.ExtensionNotFound) as error:
        raise ValueError("TLS certificate/private-key PEM is invalid") from error

    if certificate_public_key != private_public_key:
        raise ValueError("TLS certificate and private key do not match")

    current_time = now or datetime.now(timezone.utc)
    if current_time.tzinfo is None or current_time.utcoffset() is None:
        raise ValueError("TLS validation time must be timezone-aware")
    current_time = current_time.astimezone(timezone.utc)
    not_before = certificate.not_valid_before_utc
    not_after = certificate.not_valid_after_utc
    if not_before > current_time or not_after <= current_time:
        raise ValueError("TLS certificate is outside its validity period")

    try:
        address = ipaddress.ip_address(bind_host)
    except ValueError:
        try:
            dns_names = san.get_values_for_type(x509.DNSName)
        except Exception as error:
            raise ValueError("TLS certificate SAN is invalid") from error
        if bind_host.lower() not in {name.lower() for name in dns_names}:
            raise ValueError("TLS certificate SAN does not cover the Bridge bind host")
    else:
        if address not in san.get_values_for_type(x509.IPAddress):
            raise ValueError("TLS certificate SAN does not cover the Bridge bind host")

    return ValidatedCertificate(
        sha256_fingerprint=hashlib.sha256(certificate.public_bytes(
            serialization.Encoding.DER
        )).hexdigest(),
        not_valid_before=not_before,
        not_valid_after=not_after,
        subject=certificate.subject.rfc4514_string(),
    )
