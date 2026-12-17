import json
import tempfile
import unittest
from pathlib import Path
from playlist import Gtk, Playlist, imported


class RotationTest(unittest.TestCase):
    def test_import(self):
        with tempfile.TemporaryDirectory() as root:
            data = {
                "steamuser": {
                    "general": {
                        "playlists": [
                            {
                                "name": "Test",
                                "items": [
                                    "Z:\\a\\12\\scene.json",
                                    "file:///tmp/one%20two/index.html",
                                    "/tmp/gone/index.html",
                                ],
                            }
                        ]
                    }
                }
            }
            (Path(root) / "config.json").write_text(json.dumps(data))
            result = imported([Path(root) / "projects/myprojects"], {"12", "one two"})
            self.assertEqual(result, [("Test", ["12", "one two"])])

    @unittest.skipUnless(Gtk.init_check()[0], "GTK display required")
    def test_editor(self):
        items = [dict(id=str(n), title=str(n), source=str(n)) for n in range(3)]
        dialog = Playlist(None, "test", {"FollowSteamUser": "steamuser"}, items, [])
        self.addCleanup(dialog.destroy)
        self.assertEqual(dialog.values(), {"RandomizeWallpaper": False})
        dialog.mode.set_active(1)
        dialog.toggle("1")
        with self.assertRaises(ValueError):
            dialog.values()
        dialog.toggle("0")
        dialog.view.get_selection().select_path(1)
        dialog.move(-1)
        self.assertEqual(dialog.ids(), ["1", "0"])
        values = dialog.values()
        self.assertEqual(values["WallpaperWorkShopId"], "1")
        self.assertEqual(values["FollowSteamUser"], "")
        self.assertEqual(json.loads(values["RotationPlaylist"])["order"], "sequence")
        dialog.mode.set_active(3)
        self.assertEqual(json.loads(dialog.values()["RotationPlaylist"])["ids"], [])
