"""Read local Wallpaper Engine metadata without executing project scripts."""

import json
import os
from pathlib import Path
import re
import struct
from urllib.parse import quote

DATA = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
PLUGIN = "com.github.catsout.wallpaperEngineKde"
RAIN = "3623432618"


def folders(extra=()):
    roots = [
        DATA / "Steam",
        Path.home() / ".steam/steam",
        Path.home() / ".var/app/com.valvesoftware.Steam/data/Steam",
    ]
    roots.extend(Path(p) for p in extra if p)
    for root in list(roots):
        try:
            vdf = (root / "steamapps/libraryfolders.vdf").read_text(errors="replace")
            roots.extend(Path(p) for p in re.findall(r'"path"\s*"([^"]+)"', vdf, re.I))
        except OSError:
            continue
    yield DATA / "we-native/projects"
    for root in dict.fromkeys(r.resolve() for r in roots):
        steam = root / "steamapps"
        yield steam / "workshop/content/431960"
        for name in ("myprojects", "defaultprojects"):
            yield steam / "common/wallpaper_engine/projects" / name


def inside(root, name):
    if not isinstance(name, str) or not name:
        return None
    path = (root / name.replace("\\", "/")).resolve()
    return path if path.is_relative_to(root.resolve()) and path.is_file() else None


def read_projects(dirs):
    seen = set()
    for folder in dirs:
        for meta in folder.glob("*/project.json"):
            try:
                if meta.stat().st_size > 4_000_000:
                    continue
                p = json.loads(meta.read_text(encoding="utf-8-sig"))
                root = meta.parent
                kind = str(p.get("type", "")).lower()
                if kind not in ("scene", "web", "video") or root.name in seen:
                    continue
                name = p["file"]
                target = inside(root, name)
                if not target and kind == "scene" and inside(root, "scene.pkg"):
                    target = root / "scene.json"
                if not target:
                    continue
                seen.add(root.name)
                yield dict(
                    id=root.name,
                    title=str(p.get("title") or root.name),
                    kind=kind,
                    path=root,
                    preview=inside(root, p.get("preview")),
                    source="file://" + quote(str(target)) + "+" + kind,
                )
            except (
                OSError,
                ValueError,
                TypeError,
                KeyError,
                AttributeError,
                RuntimeError,
            ):
                continue


def objects(root):
    """Read only scene.json, including the PKGV0023 directory format."""
    raw = inside(root, "scene.json")
    if raw and raw.stat().st_size <= 16_000_000:
        data = raw.read_bytes()
    else:
        pkg = inside(root, "scene.pkg")
        if not pkg:
            return []
        with pkg.open("rb") as f:

            def number():
                return struct.unpack("<I", f.read(4))[0]

            def string():
                length = number()
                if length > 4096:
                    raise ValueError("Invalid entry")
                return f.read(length)

            if not string().startswith(b"PKGV"):
                return []
            count = number()
            if count > 50000:
                raise ValueError("Too many entries")
            offset, length = 0, 0
            for _ in range(count):
                key, pos, size = string(), number(), number()
                if key.lower() == b"scene.json":
                    offset, length = pos, size
            if not 0 < length <= 16_000_000:
                return []
            f.seek(offset, 1)
            data = f.read(length)
    items = json.loads(data)["objects"]
    return [
        (o["id"], str(o.get("name") or o["id"]))
        for o in items
        if isinstance(o, dict)
        and type(o.get("id")) is int
        and any(k in o for k in ("image", "sound", "text", "particle", "light"))
    ]
