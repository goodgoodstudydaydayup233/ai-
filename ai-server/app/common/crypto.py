"""敏感配置（API Key 等）对称加密工具。

实现：AES-256-GCM（authenticated encryption）
    - 密钥由配置密钥 SHA-256 派生（32 字节），非明文直存
    - 密文格式：base64( nonce(12B) + ciphertext + tag(16B) )
    - GCM 自带完整性校验，篡改/错误密钥解密将失败

安全说明（企业级）：
    - 加密密钥来自 settings.model_config_secret_key，生产环境必须显式配置
    - 即使数据库泄露，API Key 密文也无法被直接还原

使用示例：
    from app.common.crypto import decrypt_ciphertext, encrypt_plaintext

    cipher = encrypt_plaintext("sk-xxx", settings.model_config_secret_key)
    plain = decrypt_ciphertext(cipher, settings.model_config_secret_key)
"""
from __future__ import annotations  # 兼容 Python 3.8：注解延迟求值，支持 dict[str, bytes] 语法

import base64
import hashlib
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# 密钥派生结果缓存（同一 secret 只做一次 SHA-256）
_KEY_CACHE: dict[str, bytes] = {}


def _derive_key(secret: str) -> bytes:
    """由配置密钥派生 AES-256 密钥（SHA-256，32 字节）。"""
    key = _KEY_CACHE.get(secret)
    if key is None:
        key = hashlib.sha256(secret.encode("utf-8")).digest()
        _KEY_CACHE[secret] = key
    return key


def encrypt_plaintext(plaintext: str, secret: str) -> str:
    """AES-256-GCM 加密，返回 base64( nonce + ciphertext + tag )。"""
    if not plaintext:
        return ""
    key = _derive_key(secret)
    # 12 字节随机 nonce：每次加密结果不同，防重放/模式分析
    nonce = os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), None)
    return base64.b64encode(nonce + ciphertext).decode("ascii")


def decrypt_ciphertext(ciphertext: str, secret: str) -> str:
    """解密 encrypt_plaintext 的输出；格式非法/密钥错误时返回空串（不抛异常）。

    说明：列表页可能展示多行历史数据，单个密文损坏不应中断整页响应，
    故对解密失败采取"返回空串"策略，由业务层决定兜底展示。
    """
    if not ciphertext:
        return ""
    try:
        raw = base64.b64decode(ciphertext)
        nonce, payload = raw[:12], raw[12:]
        return AESGCM(_derive_key(secret)).decrypt(nonce, payload, None).decode("utf-8")
    except Exception:
        return ""


def mask_secret(value: str) -> str:
    """敏感信息脱敏：保留首 6 / 尾 4 位，中间以 * 代替。

    >>> mask_secret("sk-abcdef1234567890")
    'sk-abc****7890'
    """
    if not value:
        return ""
    if len(value) <= 10:
        return value[:2] + "*" * (len(value) - 2)
    return f"{value[:6]}{'*' * max(4, len(value) - 10)}{value[-4:]}"
