import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from margin_of_safety.production.media_acquisition import Media, cache_media, eligible, verified_provenance


class MediaTests(unittest.TestCase):
    def test_unknown_rights_blocked(self):
        self.assertFalse(eligible(Media("Genesis", "source", "download"), ["Genesis"]))

    def test_cached_provenance(self):
        with tempfile.TemporaryDirectory() as root, patch(
            "margin_of_safety.production.media_acquisition.fetch", return_value=b"sample"
        ):
            media = Media("Genesis capsule", "source", "download", "Creator", "2004", "CC0")
            cache_media(media, Path(root))
            self.assertEqual(verified_provenance(media, ["Genesis"])["creator"], "Creator")
            Path(media.local_path).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verified_provenance(media, ["Genesis"])

    def test_unrelated_media_blocked(self):
        self.assertFalse(eligible(Media("Bridge", "source", "download", rights="CC0"), ["Genesis"]))
