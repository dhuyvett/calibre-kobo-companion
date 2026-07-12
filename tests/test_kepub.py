from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from calibre_kobo_companion.calibre import CalibreBook, CalibreFormat
from calibre_kobo_companion.config import Settings
from calibre_kobo_companion.kepub import KepubConversionError, convert_epub_to_kepub, prune_kepub_cache


class KepubTests(TestCase):
    def test_prune_kepub_cache_removes_oldest_files_until_under_limit(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            settings = _settings(root, kepub_cache_max_mb=1)
            old_file = _write_cache_file(root, "old-book/old.kepub.epub", size=800_000)
            keep_file = _write_cache_file(root, "new-book/new.kepub.epub", size=400_000)
            os.utime(old_file, (1, 1))
            os.utime(keep_file, (2, 2))

            prune_kepub_cache(settings, keep_path=keep_file)

            self.assertFalse(old_file.exists())
            self.assertTrue(keep_file.exists())

    def test_prune_kepub_cache_keeps_current_file_when_over_limit(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            settings = _settings(root, kepub_cache_max_mb=1)
            keep_file = _write_cache_file(root, "book/current.kepub.epub", size=2_000_000)

            prune_kepub_cache(settings, keep_path=keep_file)

            self.assertTrue(keep_file.exists())

    def test_prune_kepub_cache_is_disabled_when_limit_is_zero(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            settings = _settings(root, kepub_cache_max_mb=0)
            old_file = _write_cache_file(root, "book/old.kepub.epub", size=2_000_000)

            prune_kepub_cache(settings)

            self.assertTrue(old_file.exists())

    def test_conversion_failure_includes_kepubify_stderr(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source_path = root / "book.epub"
            source_path.write_bytes(b"epub")
            settings = _settings(root, kepub_cache_max_mb=1)
            settings = replace(
                settings,
                enable_kepubify=True,
                kepubify_path=root / "kepubify",
            )
            book = _book(source_path)
            source_format = book.formats[0]

            with patch(
                "calibre_kobo_companion.kepub.subprocess.run",
                side_effect=subprocess.CalledProcessError(
                    1, ["kepubify"], stderr=b"error: cannot read source\n"
                ),
            ), self.assertRaisesRegex(
                KepubConversionError, "exit status 1: error: cannot read source"
            ):
                convert_epub_to_kepub(book, source_format, settings)


def _write_cache_file(root: Path, relative_path: str, *, size: int) -> Path:
    path = root / "cache" / "kepub" / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    return path


def _settings(root: Path, *, kepub_cache_max_mb: int) -> Settings:
    return Settings(
        calibre_library_path=root / "library",
        companion_db_path=root / "companion.db",
        companion_cache_path=root / "cache",
        public_base_url="http://example.test",
        kepub_cache_max_mb=kepub_cache_max_mb,
    )


def _book(source_path: Path) -> CalibreBook:
    book_format = CalibreFormat(
        "EPUB", source_path.name, source_path.stat().st_size, source_path
    )
    return CalibreBook(
        id=1,
        uuid="book-uuid",
        title="Book",
        sort=None,
        authors=(),
        description=None,
        publisher=None,
        series=None,
        series_index=1,
        language=None,
        timestamp="",
        pubdate=None,
        last_modified="",
        relative_path=Path(),
        absolute_path=source_path.parent,
        cover_path=None,
        formats=(book_format,),
    )
