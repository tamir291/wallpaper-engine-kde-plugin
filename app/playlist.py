"""Per-monitor rotation editor, with explicit opt-in to changing the active source."""

import json
from urllib.parse import unquote
from pathlib import PurePosixPath
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Pango


def imported(dirs, known):
    playlists = []
    for folder in dirs:
        if folder.name != "myprojects":
            continue
        file = folder.parent.parent / "config.json"
        try:
            if file.stat().st_size > 8_000_000:
                continue
            doc = json.loads(file.read_text(encoding="utf-8-sig"))
            for account, profile in doc.items():
                if not account.lower().startswith("steamuser"):
                    continue
                for item in profile["general"].get("playlists", []):
                    ids = []
                    for path in item.get("items", []):
                        if not isinstance(path, str):
                            continue
                        wid = PurePosixPath(
                            unquote(path).replace("\\", "/")
                        ).parent.name
                        if wid in known and wid not in ids:
                            ids.append(wid)
                    if ids:
                        playlists.append((str(item.get("name") or "Steam"), ids))
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            continue
    return playlists


class Playlist(Gtk.Dialog):
    def __init__(self, parent, monitor, cfg, projects, dirs):
        super().__init__(
            title="Плейлист  ·  " + monitor, transient_for=parent, modal=True
        )
        self.set_default_size(580, 620)
        self.add_button("Отмена", Gtk.ResponseType.CANCEL)
        self.add_button("Сохранить", Gtk.ResponseType.OK)
        self.set_default_response(Gtk.ResponseType.OK)
        self.cfg = cfg
        self.projects = {p["id"]: p for p in projects}
        params = json.loads(cfg.get("RotationPlaylist") or "{}")
        body = self.get_content_area()
        body.set_spacing(10)
        body.set_border_width(16)
        row = Gtk.Box(spacing=8)
        body.add(row)
        self.mode = Gtk.ComboBoxText()
        for name in (
            "Смена выключена",
            "По порядку",
            "Случайно из списка",
            "Случайно из библиотеки",
        ):
            self.mode.append_text(name)
        row.pack_start(self.mode, True, True, 0)
        row.add(Gtk.Label(label="Каждые"))
        self.minutes = Gtk.SpinButton.new_with_range(1, 10080, 1)
        self.minutes.set_value(int(cfg.get("SwitchTimer", 120)))
        row.add(self.minutes)
        row.add(Gtk.Label(label="мин"))
        self.on_pause = Gtk.CheckButton.new_with_label("Не менять обои на паузе")
        self.on_pause.set_active(
            cfg.get("NoRandomWhilePaused", "true") == "true"
            or cfg.get("RandomizeWallpaper") != "true"
        )
        body.add(self.on_pause)
        if cfg.get("FollowSteamUser"):
            note = Gtk.Label(
                label="При включении смены этого экрана синхронизация с выбором Steam отключится.",
                xalign=0,
            )
            note.set_line_wrap(True)
            body.add(note)
        tools = Gtk.Box(spacing=6)
        body.add(tools)
        self.tools = tools
        self.count = Gtk.Label(xalign=0)
        tools.pack_start(self.count, True, True, 0)
        existing = imported(dirs, self.projects)
        if existing:
            choices = Gtk.ComboBoxText()
            choices.append_text("Из Steam…")
            for name, _ in existing:
                choices.append_text(name[:25])
            choices.set_active(0)

            def choose(w):
                if w.get_active() > 0:
                    self.populate(existing[w.get_active() - 1][1])
                    w.set_active(0)

            choices.connect("changed", choose)
            tools.add(choices)
        for text, step in (("Выше", -1), ("Ниже", 1)):
            btn = Gtk.Button.new_with_label(text)
            btn.connect("clicked", lambda _, n=step: self.move(n))
            tools.add(btn)
        self.store = Gtk.ListStore(bool, str, str)
        self.view = Gtk.TreeView(model=self.store)
        self.view.set_reorderable(True)
        self.view.set_headers_visible(False)
        self.view.set_search_column(1)
        tick = Gtk.CellRendererToggle()
        tick.connect("toggled", lambda _, path: self.toggle(path))
        self.view.append_column(Gtk.TreeViewColumn("Включено", tick, active=0))
        title = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END, ypad=7)
        self.view.append_column(Gtk.TreeViewColumn("Обои", title, text=1))
        sc = Gtk.ScrolledWindow()
        sc.add(self.view)
        body.pack_start(sc, True, True, 0)
        self.info = Gtk.Label(xalign=0)
        self.info.set_line_wrap(True)
        body.add(self.info)
        ids = params.get("ids", [])
        enabled = cfg.get("RandomizeWallpaper") == "true" and not cfg.get(
            "FollowSteamUser"
        )
        self.mode.set_active(
            (1 if params.get("order") == "sequence" else 2)
            if enabled and ids
            else 3
            if enabled
            else 0
        )
        self.mode.connect("changed", lambda *_: self.update_state())
        self.populate(ids)
        self.show_all()

    def populate(self, ids):
        self.store.clear()
        for wid in dict.fromkeys([*ids, *self.projects]):
            if wid in self.projects:
                self.store.append([wid in ids, self.projects[wid]["title"], wid])
        self.update_state()

    def toggle(self, path):
        self.store[path][0] = not self.store[path][0]
        self.update_state()

    def move(self, step):
        model, it = self.view.get_selection().get_selected()
        if it is None:
            return
        target = model.get_path(it).get_indices()[0] + step
        if 0 <= target < len(model):
            model.swap(it, model[target].iter)
            self.view.scroll_to_cell(model.get_path(it))

    def ids(self):
        return [r[2] for r in self.store if r[0]]

    def update_state(self):
        mode = self.mode.get_active()
        active = mode in (1, 2)
        self.view.set_sensitive(active)
        self.tools.set_sensitive(active)
        self.on_pause.set_sensitive(mode != 0)
        self.minutes.set_sensitive(mode != 0)
        n = len(self.ids())
        self.count.set_text(f"Выбрано — {n}")
        self.set_response_sensitive(Gtk.ResponseType.OK, not active or n >= 2)
        self.info.set_text(
            "Отметьте минимум два фона. Порядок можно изменить перетаскиванием."
            if active
            else "Используются фильтры библиотеки KDE."
            if mode == 3
            else "Текущий фон останется на экране."
        )

    def values(self):
        mode = self.mode.get_active()
        values = {"RandomizeWallpaper": mode != 0}
        if mode == 0:
            return values
        ids = self.ids() if mode != 3 else []
        if mode != 3 and len(ids) < 2:
            raise ValueError("Выберите минимум два фона")
        values.update(
            SwitchTimer=self.minutes.get_value_as_int(),
            NoRandomWhilePaused=self.on_pause.get_active(),
            RotationPlaylist=json.dumps(
                {"order": "sequence" if mode == 1 else "shuffle", "ids": ids},
                separators=(",", ":"),
            ),
            FollowSteamUser="",
        )
        if ids and self.cfg.get("WallpaperWorkShopId") not in ids:
            values.update(
                WallpaperWorkShopId=ids[0],
                WallpaperSource=self.projects[ids[0]]["source"],
            )
        return values
