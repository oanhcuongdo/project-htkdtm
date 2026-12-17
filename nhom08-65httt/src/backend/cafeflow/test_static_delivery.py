from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from django.contrib.staticfiles import finders
from django.test import SimpleTestCase


class StaticDeliveryTests(SimpleTestCase):
    def test_collected_css_and_javascript_are_served_with_debug_off(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            assets = {
                "cafeflow/layout.css": {"text/css"},
                "cafeflow/layout.js": {"text/javascript", "application/javascript"},
            }
            for asset in assets:
                destination = root / asset
                destination.parent.mkdir(parents=True, exist_ok=True)
                copyfile(finders.find(asset), destination)

            with self.settings(DEBUG=False, STATIC_ROOT=root):
                for asset, mime_types in assets.items():
                    with self.subTest(asset=asset):
                        response = self.client.get(f"/static/{asset}?v=test")
                        self.assertEqual(response.status_code, 200)
                        self.assertIn(response["Content-Type"].split(";")[0], mime_types)
                        self.assertEqual(b"".join(response.streaming_content), (root / asset).read_bytes())
