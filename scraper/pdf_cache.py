"""Best-effort cache of successful PDF text extraction, keyed by content."""
import hashlib
import os
from pathlib import Path
import tempfile
import time

VERSION = "pdfplumber-first-six-v1"
MAX_ENTRIES = 2000
MAX_AGE = 120 * 86400


class PdfCache:
    def __init__(self, directory, version=VERSION):
        self.version = version
        self.directory = Path(directory) if directory is not None else None
        if self.directory:
            try:
                self.directory.mkdir(parents=True, exist_ok=True)
                files = sorted(self.directory.glob("*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
                for i, path in enumerate(files):
                    if i >= MAX_ENTRIES or time.time() - path.stat().st_mtime > MAX_AGE:
                        path.unlink(missing_ok=True)
            except OSError:
                pass

    def extract(self, raw, parser):
        if self.directory is None:
            return parser(raw)
        digest = hashlib.sha256(raw).hexdigest()
        path = self.directory / f"{self.version}-{digest}.txt"
        try:
            cached = path.read_text(encoding="utf-8")
            if cached.strip():
                os.utime(path, None)
                return cached
        except (OSError, UnicodeError):
            pass
        text = parser(raw)
        if text.strip():
            tmp = None
            try:
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.directory, delete=False) as handle:
                    tmp = Path(handle.name)
                    handle.write(text)
                os.replace(tmp, path)
            except OSError:
                if tmp:
                    tmp.unlink(missing_ok=True)
        return text
