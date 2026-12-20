"""Responsibility: Seal and open FormatVersion 2 shared namespace secrets using AES-256-GCM or stdlib HMAC-SHA256 fallback.
Public interface:
+-- derive_local_key(user_home)
+-- open_secret(key_bytes, token, namespace, key)
`-- seal_secret(key_bytes, value, namespace, key)
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import importlib
import importlib.util
import os
from pathlib import Path
import struct

_FORMAT_VERSION = 2
_NONCE_LENGTH = 12
_TAG_LENGTH = 16
_HEADER_LENGTH = 1 + _NONCE_LENGTH + _TAG_LENGTH
_STDLIB_PREFIX = "stdv2:"


def _associated_data(namespace: str, key: str) -> bytes:
    ns_bytes = namespace.encode("utf-8")
    key_bytes = key.encode("utf-8")
    return struct.pack(
        f">Bi{len(ns_bytes)}si{len(key_bytes)}s",
        _FORMAT_VERSION,
        len(ns_bytes),
        ns_bytes,
        len(key_bytes),
        key_bytes,
    )


def derive_local_key(user_home: Path) -> bytes:
    """Resolve or generate a 32-byte local FormatVersion 2 secret custody key under ~/.nyssa-ai/."""
    nyssa_dir = user_home.resolve() / ".nyssa-ai"
    for candidate_name in (".agent-skills-local-key", ".product-factory-local-key"):
        candidate = nyssa_dir / candidate_name
        if candidate.is_file():
            raw_existing = candidate.read_bytes()
            if len(raw_existing) == 32:
                return raw_existing
    key_file = nyssa_dir / ".agent-skills-local-key"
    key_file.parent.mkdir(parents=True, exist_ok=True)
    raw = os.urandom(32)
    key_file.write_bytes(raw)
    return raw


def _stdlib_keystream(enc_key: bytes, nonce: bytes, length: int) -> bytes:
    blocks: list[bytes] = []
    counter = 0
    produced = 0
    while produced < length:
        block = hmac.new(enc_key, nonce + struct.pack(">I", counter), hashlib.sha256).digest()
        blocks.append(block)
        produced += len(block)
        counter += 1
    return b"".join(blocks)[:length]


def seal_secret(key_bytes: bytes, value: str, namespace: str, key: str) -> tuple[str, str]:
    """Encrypt a secret string bound to (namespace, key) authenticated associated data."""
    if importlib.util.find_spec("nyssa_ai_configuration") is not None:
        mod = importlib.import_module("nyssa_ai_configuration.encryption.configuration_cipher_aes_gcm")
        cipher_cls = getattr(mod, "ConfigurationCipherAesGcm", None)
        if cipher_cls is not None:
            created = cipher_cls.create(key_bytes)
            if getattr(created, "is_ok", False):
                sealed = created.value.seal(value, namespace, key)
                if getattr(sealed, "is_ok", False) and isinstance(sealed.value, str):
                    return sealed.value, "nyssa-ai-configuration"
    if importlib.util.find_spec("cryptography") is not None:
        aead_mod = importlib.import_module("cryptography.hazmat.primitives.ciphers.aead")
        aes_cls = getattr(aead_mod, "AESGCM")
        nonce = os.urandom(_NONCE_LENGTH)
        aad = _associated_data(namespace, key)
        ct_with_tag: bytes = aes_cls(key_bytes).encrypt(nonce, value.encode("utf-8"), aad)
        ciphertext = ct_with_tag[:-_TAG_LENGTH]
        tag = ct_with_tag[-_TAG_LENGTH:]
        payload = bytes([_FORMAT_VERSION]) + nonce + tag + ciphertext
        token = base64.urlsafe_b64encode(payload).rstrip(b"=").decode("ascii")
        return token, "aes256gcm"

    nonce = os.urandom(_NONCE_LENGTH)
    aad = _associated_data(namespace, key)
    enc_key = hmac.new(key_bytes, b"enc:" + aad, hashlib.sha256).digest()
    mac_key = hmac.new(key_bytes, b"mac:" + aad, hashlib.sha256).digest()
    plain = value.encode("utf-8")
    stream = _stdlib_keystream(enc_key, nonce, len(plain))
    ciphertext = bytes(a ^ b for a, b in zip(plain, stream, strict=True))
    tag = hmac.new(mac_key, bytes([_FORMAT_VERSION]) + nonce + aad + ciphertext, hashlib.sha256).digest()[:_TAG_LENGTH]
    payload = bytes([_FORMAT_VERSION]) + nonce + tag + ciphertext
    encoded = base64.urlsafe_b64encode(payload).rstrip(b"=").decode("ascii")
    return _STDLIB_PREFIX + encoded, "stdlib-hmac-v2"


def open_secret(key_bytes: bytes, token: str, namespace: str, key: str) -> str | None:
    """Decrypt and authenticate a FormatVersion 2 sealed secret token."""
    if not token or not token.strip():
        return None
    if token.startswith(_STDLIB_PREFIX):
        raw_tok = token[len(_STDLIB_PREFIX) :]
        padded = raw_tok + "=" * ((4 - len(raw_tok) % 4) % 4)
        try:
            payload = base64.urlsafe_b64decode(padded.encode("ascii"))
        except Exception:
            return None
        if len(payload) < _HEADER_LENGTH or payload[0] != _FORMAT_VERSION:
            return None
        nonce = payload[1 : 1 + _NONCE_LENGTH]
        tag = payload[1 + _NONCE_LENGTH : _HEADER_LENGTH]
        ciphertext = payload[_HEADER_LENGTH:]
        aad = _associated_data(namespace, key)
        enc_key = hmac.new(key_bytes, b"enc:" + aad, hashlib.sha256).digest()
        mac_key = hmac.new(key_bytes, b"mac:" + aad, hashlib.sha256).digest()
        expected_tag = hmac.new(
            mac_key, bytes([_FORMAT_VERSION]) + nonce + aad + ciphertext, hashlib.sha256
        ).digest()[:_TAG_LENGTH]
        if not hmac.compare_digest(tag, expected_tag):
            return None
        stream = _stdlib_keystream(enc_key, nonce, len(ciphertext))
        plain = bytes(a ^ b for a, b in zip(ciphertext, stream, strict=True))
        return plain.decode("utf-8")

    if importlib.util.find_spec("nyssa_ai_configuration") is not None:
        mod = importlib.import_module("nyssa_ai_configuration.encryption.configuration_cipher_aes_gcm")
        cipher_cls = getattr(mod, "ConfigurationCipherAesGcm", None)
        if cipher_cls is not None:
            created = cipher_cls.create(key_bytes)
            if getattr(created, "is_ok", False):
                opened = created.value.open(token, namespace, key)
                if getattr(opened, "is_ok", False) and isinstance(opened.value, str):
                    return opened.value
                return None

    if importlib.util.find_spec("cryptography") is not None:
        padded = token + "=" * ((4 - len(token) % 4) % 4)
        try:
            payload = base64.urlsafe_b64decode(padded.encode("ascii"))
        except Exception:
            return None
        if len(payload) < _HEADER_LENGTH or payload[0] != _FORMAT_VERSION:
            return None
        nonce = payload[1 : 1 + _NONCE_LENGTH]
        tag = payload[1 + _NONCE_LENGTH : _HEADER_LENGTH]
        ciphertext = payload[_HEADER_LENGTH:]
        aad = _associated_data(namespace, key)
        aead_mod = importlib.import_module("cryptography.hazmat.primitives.ciphers.aead")
        aes_cls = getattr(aead_mod, "AESGCM")
        try:
            plaintext: bytes = aes_cls(key_bytes).decrypt(nonce, ciphertext + tag, aad)
            return plaintext.decode("utf-8")
        except Exception:
            return None
    return None
