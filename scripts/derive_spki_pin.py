#!/usr/bin/env python3
"""Derive an OkHttp CertificatePinner SPKI SHA-256 pin from a PEM certificate."""

from __future__ import annotations

import argparse
import base64
import hashlib
import sys
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def spki_pin_from_pem(pem_data: bytes) -> str:
    """Return the OkHttp sha256/<base64> pin for one PEM X.509 certificate."""
    if not isinstance(pem_data, bytes) or not pem_data:
        raise ValueError("input is not a non-empty PEM certificate")
    try:
        certificate = x509.load_pem_x509_certificate(pem_data)
    except (TypeError, ValueError) as error:
        raise ValueError("input is not a valid PEM X.509 certificate") from error

    spki_der = certificate.public_key().public_bytes(
        Encoding.DER,
        PublicFormat.SubjectPublicKeyInfo,
    )
    digest = hashlib.sha256(spki_der).digest()
    return "sha256/" + base64.b64encode(digest).decode("ascii")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Print an OkHttp sha256/<base64> SPKI pin from a PEM X.509 certificate."
    )
    parser.add_argument("certificate", type=Path, help="path to a PEM X.509 certificate")
    args = parser.parse_args(argv)

    try:
        pin = spki_pin_from_pem(args.certificate.read_bytes())
    except OSError:
        print("error: unable to read certificate file", file=sys.stderr)
        return 2
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    print(pin)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
