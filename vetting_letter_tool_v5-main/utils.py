from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image, UnidentifiedImageError

ALLOWED_IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.webp'}
ALLOWED_IMAGE_MIME_HINTS = {
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.webp': 'image/webp',
}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def now_iso() -> str:
    return datetime.now().isoformat(timespec='seconds')


def today_text() -> str:
    return datetime.now().strftime('%d %b %Y')


def slugify(value: str) -> str:
    value = re.sub(r'[^A-Za-z0-9]+', '_', (value or '').strip().lower())
    value = re.sub(r'_+', '_', value).strip('_')
    return value or 'document'


def safe_filename(filename: str) -> str:
    filename = os.path.basename(filename or '')
    filename = re.sub(r'[^A-Za-z0-9._-]+', '_', filename)
    return filename[:180] or 'file'


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def listify(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def normalize_text_lines(lines: list[str]) -> list[str]:
    return [str(x).strip() for x in lines if str(x).strip()]


def appendices_label(index: int) -> str:
    # 0 -> A, 1 -> B ... 7 -> H, 8 -> J (skip I)
    alphabet = [c for c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ' if c != 'I']
    base = len(alphabet)
    n = index
    letters = ''
    while True:
        letters = alphabet[n % base] + letters
        n = n // base - 1
        if n < 0:
            break
    return letters


def roman_numeral(number: int) -> str:
    values = [(1000, 'M'), (900, 'CM'), (500, 'D'), (400, 'CD'), (100, 'C'), (90, 'XC'), (50, 'L'), (40, 'XL'), (10, 'X'), (9, 'IX'), (5, 'V'), (4, 'IV'), (1, 'I')]
    n = max(1, int(number))
    result = []
    for value, symbol in values:
        while n >= value:
            result.append(symbol)
            n -= value
    return ''.join(result)


def validate_image_bytes(data: bytes, ext: str) -> tuple[int, int]:
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError('Screenshot file is too large. Max 10 MB per file.')
    try:
        from io import BytesIO
        with Image.open(BytesIO(data)) as img:
            img.verify()
        with Image.open(BytesIO(data)) as img:
            return img.size
    except UnidentifiedImageError as exc:
        raise ValueError('Uploaded file is not a valid image.') from exc
    except Exception as exc:
        raise ValueError('Unable to read the uploaded image.') from exc


def sanitize_and_save_image(raw: bytes, dest: Path, max_width: int | None = 1600) -> dict[str, Any]:
    from io import BytesIO
    with Image.open(BytesIO(raw)) as img:
        mode = img.mode
        if img.mode not in ('RGB', 'RGBA'):
            img = img.convert('RGB')
        width, height = img.size
        if max_width and width > max_width:
            new_height = int(height * max_width / width)
            img = img.resize((max_width, new_height), Image.LANCZOS)
            width, height = img.size
        ensure_dir(dest.parent)
        img.save(dest, format='PNG', optimize=True)
        return {'width': width, 'height': height, 'path': str(dest)}


def clamp_int(value: Any, default: int = 0, min_value: int | None = None, max_value: int | None = None) -> int:
    try:
        iv = int(float(str(value).strip()))
    except Exception:
        iv = default
    if min_value is not None:
        iv = max(min_value, iv)
    if max_value is not None:
        iv = min(max_value, iv)
    return iv


def clamp_float(value: Any, default: float = 0.0, min_value: float | None = None, max_value: float | None = None) -> float:
    try:
        fv = float(str(value).strip())
    except Exception:
        fv = default
    if min_value is not None:
        fv = max(min_value, fv)
    if max_value is not None:
        fv = min(max_value, fv)
    return fv


def safe_json_loads(text: str | None, default: Any):
    if not text:
        return default
    try:
        return json.loads(text)
    except Exception:
        return default


def safe_json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def copytree_clean(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
