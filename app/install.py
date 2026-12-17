"""Install the controller and menu actions for the current desktop user."""

from pathlib import Path
import shutil, subprocess
from catalog import DATA


def install():
    folder = DATA / "we-native/controller"
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("control.py", "catalog.py", "playlist.py"):
        shutil.copyfile(Path(__file__).with_name(name), folder / name)
    apps = DATA / "applications"
    apps.mkdir(parents=True, exist_ok=True)
    target = apps / "we-kde.desktop"
    path = str(folder / "control.py")
    if any(c in path for c in '"$\n`\\%'):
        raise ValueError("Unsupported character in data directory")
    command = f'/usr/bin/python3 "{path}"'
    content = f"""[Desktop Entry]
Type=Application
Name=Wallpaper Engine (KDE)
Comment=Управление обоями всех мониторов
Icon=preferences-desktop-wallpaper
Exec={command}
Categories=Settings;DesktopSettings;
Keywords=Wallpaper;Engine;Workshop;обои;
Actions=Pause;Resume;Workshop;

[Desktop Action Pause]
Name=Приостановить на всех мониторах
Exec={command} pause

[Desktop Action Resume]
Name=Возобновить на всех мониторах
Exec={command} resume

[Desktop Action Workshop]
Name=Открыть Steam Workshop
Exec=xdg-open https://steamcommunity.com/app/431960/workshop/
"""
    target.write_text(content)
    if shutil.which("kbuildsycoca6"):
        subprocess.run(["kbuildsycoca6"], check=True)


if __name__ == "__main__":
    install()
