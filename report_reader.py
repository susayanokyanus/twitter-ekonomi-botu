"""Rapor klasörlerini tarar ve rapor metnini okur.

Aynı adlı .md ve .pdf varsa .md okunur (daha temiz metin); yalnızca PDF'i olan
raporlar pypdf ile okunur.
"""

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List

import config

SUPPORTED = (".md", ".pdf")


@dataclass
class Report:
    path: Path
    text: str

    @property
    def name(self) -> str:
        return self.path.stem

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(self.text.encode("utf-8")).hexdigest()


def find_report_files(dirs: Iterable[Path] = None) -> List[Path]:
    dirs = list(dirs) if dirs is not None else config.REPORT_DIRS
    chosen = {}
    for d in dirs:
        if not d.is_dir():
            print(f"⚠️ Rapor klasörü bulunamadı: {d}")
            continue
        for p in sorted(d.rglob("*")):
            if p.suffix.lower() not in SUPPORTED or p.name.startswith("."):
                continue
            key = (p.parent, p.stem)
            # .md, aynı adlı .pdf'in önüne geçer.
            if key not in chosen or p.suffix.lower() == ".md":
                chosen[key] = p
    return sorted(chosen.values())


def read_report(path: Path) -> Report:
    if path.suffix.lower() == ".md":
        text = path.read_text(encoding="utf-8", errors="replace")
    else:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
    return Report(path=path, text=text.strip())


if __name__ == "__main__":
    for f in find_report_files():
        r = read_report(f)
        print(f"{len(r.text):>7} karakter  {f.name}")
