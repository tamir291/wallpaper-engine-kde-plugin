#!/usr/bin/python3
import json
import subprocess
import sys
import struct
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GdkPixbuf, GLib, Pango, GObject
from playlist import Playlist
from catalog import folders, read_projects, objects, PLUGIN, RAIN


def run(*args):
    return subprocess.check_output(
        args, text=True, timeout=8, stderr=subprocess.STDOUT
    ).strip()


def plasma(js):
    return run(
        "qdbus-qt6",
        "org.kde.plasmashell",
        "/PlasmaShell",
        "org.kde.PlasmaShell.evaluateScript",
        js,
    )


def monitors():
    screens = json.loads(
        plasma(
            "print(JSON.stringify(desktops().map(d=>{let g=screenGeometry(d.screen);return [d.screen,g.x,g.y]})))"
        )
    )
    outputs = json.loads(run("kscreen-doctor", "-j"))["outputs"]
    out = []
    for o in sorted(outputs, key=lambda o: o.get("priority", 0)):
        if not o["enabled"]:
            continue
        indices = [i for i, x, y in screens if (x, y) == (o["pos"]["x"], o["pos"]["y"])]
        if len(indices) == 1:
            out.append((indices[0], o["name"], o["size"]["width"], o["size"]["height"]))
    if not out:
        raise ValueError("Не удалось сопоставить экраны Plasma и KScreen")
    return out


def config(i):
    raw = run(
        "qdbus-qt6",
        "org.kde.plasmashell",
        "/PlasmaShell",
        "org.kde.PlasmaShell.wallpaper",
        str(i),
    )
    return dict(line.split(": ", 1) for line in raw.splitlines() if ": " in line)


def save(i, values):
    # Only JSON literals enter the Plasma scripting API.
    js = """var d=desktopForScreen(%d), plugin=%s, c=%s;
    if(d.wallpaperPlugin!==plugin) throw Error("Выберите Wallpaper Engine for Kde в параметрах рабочего стола");
    d.currentConfigGroup=["Wallpaper",plugin,"General"];
    for(let k in c) d.writeConfig(k,c[k]);
    d.reloadConfig();print("OK")""" % (int(i), json.dumps(PLUGIN), json.dumps(values))
    if plasma(js) != "OK":
        raise ValueError("Plasma не применила настройки")
    actual = config(i)
    for key, value in values.items():
        expected = str(value).lower() if isinstance(value, bool) else str(value)
        if actual.get(key, "") != expected:
            raise ValueError("Проверьте значение в KDE — " + key)


def label(text):
    w = Gtk.Label(label=text, xalign=0)
    w.set_ellipsize(Pango.EllipsizeMode.END)
    w.set_tooltip_text(text)
    return w


def button(text, callback):
    w = Gtk.Button.new_with_label(text)
    w.connect("clicked", lambda *_: callback())
    return w


def stack(vertical=True, spacing=10):
    return Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL
        if vertical
        else Gtk.Orientation.HORIZONTAL,
        spacing=spacing,
    )


def scroll(child):
    s = Gtk.ScrolledWindow()
    s.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    s.add(child)
    return s


class Panel(Gtk.Window):
    def __init__(self):
        super().__init__(title="Wallpaper Engine · KDE")
        self.set_default_size(1060, 690)
        self.set_size_request(760, 470)
        self.set_border_width(18)
        self.connect("destroy", Gtk.main_quit)
        self.outputs = monitors()
        self.current = None
        body = stack()
        self.add(body)
        top = stack(False)
        body.pack_start(top, False, False, 0)
        self.screens = Gtk.ComboBoxText()
        for i, name, w, h in self.outputs:
            self.screens.append_text(
                f"{name}    {w} × {h}" + ("    ·    основной" if i == 0 else "")
            )
        top.pack_start(self.screens, False, False, 0)
        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text("Поиск по названию или номеру Workshop")
        top.pack_start(self.search, True, True, 0)
        top.add(button("Обновить", self.reload))
        top.add(
            button(
                "Workshop",
                lambda: subprocess.Popen(
                    ["xdg-open", "https://steamcommunity.com/app/431960/workshop/"]
                ),
            )
        )
        center = stack(False, 18)
        body.pack_start(center, True, True, 0)
        self.grid = Gtk.FlowBox()
        self.grid.set_min_children_per_line(1)
        self.grid.set_max_children_per_line(5)
        self.grid.set_homogeneous(True)
        self.grid.set_valign(Gtk.Align.START)
        self.grid.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.grid.set_row_spacing(8)
        self.grid.set_column_spacing(8)
        self.grid.connect("selected-children-changed", self.selected)
        self.grid.set_filter_func(
            lambda c: (
                self.search.get_text().casefold()
                in (c.project["title"] + " " + c.project["id"]).casefold()
            )
        )
        self.search.connect("search-changed", self.filter_projects)
        center.pack_start(scroll(self.grid), True, True, 0)
        self.right = stack()
        pane = scroll(self.right)
        pane.set_size_request(320, -1)
        center.pack_end(pane, False, False, 0)
        foot = stack(False)
        body.pack_end(foot, False, False, 0)
        self.status = label("")
        foot.pack_start(self.status, True, True, 0)
        self.playlist_button = button("Плейлист", self.edit_playlist)
        foot.add(self.playlist_button)
        foot.add(button("Параметры KDE", self.advanced))
        self.apply = button("Применить", self.commit)
        self.apply.get_style_context().add_class("suggested-action")
        foot.add(self.apply)
        self.screens.connect("changed", lambda *_: self.reload())
        self.screens.set_active(0)

    def message(self, s):
        self.status.set_text(s)
        self.status.set_tooltip_text(s)

    def target(self):
        target = self.outputs[self.screens.get_active()]
        if target not in monitors():
            raise ValueError("Мониторы изменились. Откройте приложение заново.")
        return target[0]

    def edit_playlist(self):
        try:
            i = self.target()
            cfg = config(i)
            if cfg.get("GlobalMode") == "true" or cfg.get("wallpaperPlugin") != PLUGIN:
                raise ValueError(
                    "Сначала выберите раздельные настройки Wallpaper Engine в KDE"
                )
            if "RotationPlaylist" not in cfg:
                raise ValueError("Обновите плагин и перезапустите Plasma")
            dialog = Playlist(
                self,
                self.outputs[self.screens.get_active()][1],
                cfg,
                self.projects,
                self.dirs,
            )
            try:
                if dialog.run() != Gtk.ResponseType.OK:
                    return
                values = dialog.values()
            finally:
                dialog.destroy()
            if self.target() != i:
                raise ValueError("Монитор изменился")
            save(i, values)
            self.reload()
            self.message(
                "Плейлист сохранён"
                if values["RandomizeWallpaper"]
                else "Смена выключена"
            )
        except Exception as e:
            self.message(str(e))

    def advanced(self):
        try:
            plasma("desktopForScreen(%d).showConfigurationInterface()" % self.target())
        except Exception as e:
            self.message(str(e))

    def filter_projects(self, *_):
        self.grid.invalidate_filter()
        matches = [c for c in self.grid.get_children() if c.get_child_visible()]
        self.apply.set_sensitive(
            bool(matches)
            and self.cfg.get("wallpaperPlugin") == PLUGIN
            and self.cfg.get("GlobalMode") != "true"
        )
        if not matches:
            self.message(
                "Нет совпадений" if self.search.get_text() else "Нет доступных обоев"
            )
        elif self.search.get_text():
            self.message(f"Найдено — {len(matches)}")
            if (
                not self.grid.get_selected_children()
                or self.grid.get_selected_children()[0] not in matches
            ):
                self.grid.select_child(matches[0])
        else:
            if not self.grid.get_selected_children():
                self.grid.select_child(matches[0])
            self.message(f"Обоев в библиотеке — {len(matches)}")
        if self.cfg.get("GlobalMode") == "true":
            self.message("Общий фон включён. Отключите его в параметрах KDE.")

    def reload(self):
        self.apply.set_sensitive(False)
        self.playlist_button.set_sensitive(False)
        self.current = None
        for c in self.grid.get_children():
            self.grid.remove(c)
        for c in self.right.get_children():
            self.right.remove(c)
        try:
            self.cfg = config(self.target())
            self.data = json.loads(self.cfg.get("LayerSettings") or "{}")
            if not isinstance(self.data, dict):
                raise ValueError("Повреждены настройки слоёв")
            self.search.set_text("")
            active = None
            self.dirs = list(folders([self.cfg.get("SteamLibraryPath")]))
            self.projects = projects = list(read_projects(self.dirs))
            self.playlist_button.set_sensitive(True)
            self.playlist_button.set_label(
                "Плейлист  •"
                if self.cfg.get("RandomizeWallpaper") == "true"
                else "Плейлист"
            )
            projects.sort(key=lambda p: (not p["id"].isdigit(), p["title"].casefold()))
            for p in projects:
                child = Gtk.FlowBoxChild()
                child.project = p
                tile = stack(spacing=5)
                tile.set_border_width(5)
                image = Gtk.Image.new_from_icon_name(
                    "image-x-generic", Gtk.IconSize.DIALOG
                )
                if p["preview"]:
                    try:
                        image.set_from_pixbuf(
                            GdkPixbuf.Pixbuf.new_from_file_at_scale(
                                str(p["preview"]), 180, 100, True
                            )
                        )
                    except GLib.Error:
                        pass
                image.set_size_request(180, 100)
                tile.add(image)
                title = label(p["title"])
                title.set_max_width_chars(19)
                tile.add(title)
                sub = label(
                    {"video": "Видео", "web": "Веб", "scene": "Сцена"}[p["kind"]]
                    + ("   ·   " + p["id"] if p["id"].isdigit() else "")
                )
                sub.get_style_context().add_class("dim-label")
                tile.add(sub)
                child.add(tile)
                self.grid.add(child)
                if p["id"] == self.cfg.get("WallpaperWorkShopId"):
                    active = child
            self.grid.show_all()
            if active:
                self.grid.select_child(active)
            self.message(
                f"Обоев в библиотеке — {len(projects)}"
                if projects
                else "Нет обоев. Подпишитесь в Workshop и нажмите «Обновить»."
            )
            if self.cfg.get("FollowSteamUser"):
                self.message("Включено следование за Steam. Показан резервный фон.")
            if self.cfg.get("wallpaperPlugin") != PLUGIN:
                self.message("В параметрах KDE выберите Wallpaper Engine for Kde")
        except Exception as e:
            self.message(str(e))

    def selected(self, *_):
        children = self.grid.get_selected_children()
        if not children:
            return
        p = children[0].project
        self.current = p
        for c in self.right.get_children():
            self.right.remove(c)

        def heading(s):
            h = label(s)
            h.set_markup("<b>" + GLib.markup_escape_text(s) + "</b>")
            self.right.add(h)

        def check(name, on):
            w = Gtk.CheckButton.new_with_label(name)
            w.set_active(on)
            self.right.add(w)
            return w

        def combo(values, index):
            w = Gtk.ComboBoxText()
            for s in values:
                w.append_text(s)
            w.set_active(index)
            self.right.add(w)
            return w

        cfg = self.cfg
        heading(p["title"])
        opt = self.data.get(p["id"], {})
        if p["id"] == RAIN:
            self.native = check("Заменить исходные панели", opt.get("native", True))
            self.clock = check("Часы", opt.get("clock", True))
            self.date = check("Дата и день недели", opt.get("date", True))
            self.media = check("Трек во время воспроизведения", opt.get("media", True))
            for w in (self.clock, self.date, self.media):
                self.native.bind_property(
                    "active", w, "sensitive", GObject.BindingFlags.SYNC_CREATE
                )
        heading("Воспроизведение")
        self.pause = combo(
            [
                "Без автопаузы",
                "Любое окно",
                "Развёрнутое окно",
                "Активное окно",
                "Активное или развёрнутое",
                "Полноэкранное окно",
            ],
            int(cfg.get("PauseMode", 5)),
        )
        self.local = check(
            "Только окна этого монитора", cfg.get("PauseFilterByScreen") == "true"
        )
        rules = Gtk.Expander(label="Правила для приложений")
        fields = stack()
        rules.add(fields)
        self.right.add(rules)
        self.rules = {}
        for key, title in (
            ("PauseApps", "Пауза даже в оконном режиме"),
            ("IgnoreApps", "Игнорировать при автопаузе"),
        ):
            entry = Gtk.Entry()
            entry.set_placeholder_text("Например, firefox, org.kde.konsole")
            entry.set_text(cfg.get(key, ""))
            fields.add(label(title))
            fields.add(entry)
            self.rules[key] = entry
        hint = Gtk.Label(
            label="Имена или ID приложений через запятую. Свёрнутые окна пропускаются. Исключения имеют приоритет.",
            xalign=0,
        )
        hint.set_line_wrap(True)
        hint.set_max_width_chars(32)
        fields.add(hint)
        self.manual = check("Приостановить обои", cfg.get("ManualPause") == "true")
        self.mute = check("Без звука", cfg.get("MuteAudio") == "true")
        extra = Gtk.Expander(label="Громкость, скорость и пауза")
        options = stack()
        extra.add(options)
        self.right.add(extra)
        self.numeric = {}
        for key, title, low, high, step in (
            ("Volume", "Громкость, %", 0, 100, 1),
            ("Speed", "Скорость, ×", 0.1, 16, 0.1),
            ("ResumeTime", "Задержка запуска, мс", 1, 60000, 50),
        ):
            if key not in cfg or (p["kind"] == "web" and key != "ResumeTime"):
                continue
            row = stack(False)
            row.pack_start(label(title), True, True, 0)
            field = Gtk.SpinButton.new_with_range(low, high, step)
            field.set_value(float(cfg[key]))
            self.numeric[key] = field
            row.add(field)
            options.add(row)
        self.flags = {}
        for key, title in (
            ("MouseInput", "Реакция на мышь"),
            ("PauseOnGamemode", "Пауза при GameMode"),
            ("PauseOnBatPower", "Пауза при работе от батареи"),
        ):
            if key not in cfg or (key == "MouseInput" and p["kind"] == "video"):
                continue
            field = Gtk.CheckButton.new_with_label(title)
            field.set_active(cfg[key] == "true")
            self.flags[key] = field
            options.add(field)
        self.scale = combo(
            ["Вписать", "Заполнить экран", "Растянуть"], int(cfg.get("DisplayMode", 1))
        )
        fps = stack(False)
        fps.pack_start(label("Кадров/с для сцен"), True, True, 0)
        self.rate = Gtk.SpinButton.new_with_range(1, 240, 1)
        self.rate.set_value(int(cfg.get("Fps", 30)))
        fps.add(self.rate)
        self.right.add(fps)
        self.rate.set_sensitive(p["kind"] == "scene")
        if cfg.get("FollowSteamUser"):
            self.follow = check(
                "Следовать выбору Steam", p["id"] == cfg.get("WallpaperWorkShopId")
            )
        self.layers = {}
        if p["kind"] == "scene":
            try:
                rows = objects(p["path"])
            except (OSError, ValueError, KeyError, TypeError, struct.error):
                rows = []
                self.message("Список слоёв недоступен")
            if rows:
                exp = Gtk.Expander(label=f"Слои сцены  ·  {len(rows)}")
                column = stack()
                exp.add(column)
                self.right.add(exp)
                for key, name in rows:
                    w = Gtk.CheckButton.new_with_label(name)
                    w.get_child().set_ellipsize(Pango.EllipsizeMode.END)
                    w.set_tooltip_text(name)
                    w.set_active(key not in opt.get("hidden", []))
                    column.add(w)
                    self.layers[key] = w
                    if p["id"] == RAIN and key in (
                        434,
                        446,
                        449,
                        450,
                        451,
                        207,
                        437,
                        438,
                        439,
                        444,
                    ):
                        self.native.bind_property(
                            "active",
                            w,
                            "sensitive",
                            GObject.BindingFlags.SYNC_CREATE
                            | GObject.BindingFlags.INVERT_BOOLEAN,
                        )
        self.right.show_all()
        self.apply.set_sensitive(
            cfg.get("wallpaperPlugin") == PLUGIN and cfg.get("GlobalMode") != "true"
        )
        if cfg.get("GlobalMode") == "true":
            self.message("Отключите общий фон в параметрах KDE для раздельного выбора.")

    def commit(self):
        try:
            p = self.current
            if (
                not p
                or not self.grid.get_selected_children()
                or not self.grid.get_selected_children()[0].get_child_visible()
            ):
                raise ValueError("Выберите обои из списка")
            opt = self.data.setdefault(p["id"], {})
            if self.layers:
                opt["hidden"] = [
                    i for i, w in self.layers.items() if not w.get_active()
                ]
            if p["id"] == RAIN:
                for key in ("native", "clock", "date", "media"):
                    opt[key] = getattr(self, key).get_active()
            values = dict(
                WallpaperWorkShopId=p["id"],
                WallpaperSource=p["source"],
                LayerSettings=json.dumps(self.data, separators=(",", ":")),
                ManualPause=self.manual.get_active(),
                MuteAudio=self.mute.get_active(),
                PauseMode=self.pause.get_active(),
                PauseFilterByScreen=self.local.get_active(),
                DisplayMode=self.scale.get_active(),
                Fps=self.rate.get_value_as_int(),
            )
            if self.cfg.get("FollowSteamUser") and not self.follow.get_active():
                values["FollowSteamUser"] = ""
            if p["id"] != self.cfg.get("WallpaperWorkShopId"):
                values["RandomizeWallpaper"] = False
            i = self.target()
            for key, field in self.numeric.items():
                value = (
                    round(field.get_value(), 1)
                    if key == "Speed"
                    else field.get_value_as_int()
                )
                if value != float(self.cfg[key]):
                    values[key] = int(value) if value == int(value) else value
            for key, field in self.flags.items():
                if field.get_active() != (self.cfg[key] == "true"):
                    values[key] = field.get_active()
            for key, entry in self.rules.items():
                if key in self.cfg:
                    values[key] = entry.get_text().strip()
            save(i, values)
            self.cfg = config(i)
            self.playlist_button.set_label(
                "Плейлист  •"
                if self.cfg.get("RandomizeWallpaper") == "true"
                else "Плейлист"
            )
            if hasattr(self, "follow") and not self.cfg.get("FollowSteamUser"):
                self.follow.set_sensitive(False)
            self.message(
                "Сохранено   ·   "
                + self.outputs[self.screens.get_active()][1]
                + "   ·   "
                + p["title"]
            )
        except Exception as e:
            self.message("Ошибка — " + str(e))


if __name__ == "__main__":
    try:
        if len(sys.argv) > 1 and sys.argv[1] in ("pause", "resume"):
            for i, *_ in monitors():
                if config(i).get("wallpaperPlugin") == PLUGIN:
                    save(i, {"ManualPause": sys.argv[1] == "pause"})
        else:
            window = Panel()
            window.show_all()
            Gtk.main()
    except Exception as e:
        dialog = Gtk.MessageDialog(
            text="Wallpaper Engine",
            message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.CLOSE,
        )
        dialog.format_secondary_text(str(e))
        dialog.run()
        sys.exit(1)
