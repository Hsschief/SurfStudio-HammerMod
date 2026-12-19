# SPDX-License-Identifier: GPL-3.0-only
"""Steam discovery and local, per-user Workshop Tools setup."""
import json
import os
from pathlib import Path
import re

CONFIG = Path(os.getenv('LOCALAPPDATA') or Path.home()) / 'SurfStudio-HammerMod' / 'settings.json'
GAME = 'Counter-Strike Global Offensive'
TEMPLATE = 'content/csgo/maps/templates/template_defuse.vmap'


def steam_folders():
    import winreg
    for hive, key, value in [
        (winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam', 'SteamPath'),
        (winreg.HKEY_LOCAL_MACHINE, r'Software\WOW6432Node\Valve\Steam', 'InstallPath'),
        (winreg.HKEY_LOCAL_MACHINE, r'Software\Valve\Steam', 'InstallPath'),
    ]:
        try:
            with winreg.OpenKey(hive, key) as handle:
                yield Path(winreg.QueryValueEx(handle, value)[0])
        except OSError:
            continue
    yield Path(os.getenv('ProgramFiles(x86)', r'C:\Program Files (x86)')) / 'Steam'


def libraries(steam):
    yield steam
    for folder in ['steamapps', 'config']:
        try:
            data = (steam / folder / 'libraryfolders.vdf').read_text(encoding='utf-8-sig')
        except (OSError, UnicodeError):
            continue
        for value in re.findall(r'^\s*"(?:path|\d+)"\s+"([^"]+)"', data, re.M | re.I):
            path = Path(value.replace('\\\\', '\\'))
            if path.is_absolute():
                yield path


def discover(roots=None):
    for root in dict.fromkeys(steam_folders() if roots is None else roots):
        for lib in dict.fromkeys(libraries(root)):
            path = lib / 'steamapps' / 'common' / GAME
            if (path / TEMPLATE).is_file():
                return path
    return None


def addons(path):
    try:
        return sorted(p.name for p in (path/'content/csgo_addons').iterdir() if p.is_dir())
    except OSError:
        return []


def configure(path):
    import banks
    if not (path / TEMPLATE).is_file():
        raise ValueError('Choose the CS2 installation containing content and game. Install Workshop Tools first.')
    if not addons(path):
        raise ValueError('Create an addon in CS2 Workshop Tools first, then click Refresh.')
    banks.CS = path
    banks.ADDONS = path / 'content/csgo_addons'


def remember(path, addon, config=CONFIG):
    config.parent.mkdir(parents=True, exist_ok=True)
    temp = config.with_suffix('.tmp')
    temp.write_text(json.dumps(dict(root=str(path), addon=addon)), encoding='utf-8')
    temp.replace(config)


def read_settings(config=CONFIG):
    try:
        data = json.loads(config.read_text(encoding='utf-8'))
        return Path(data['root']), str(data['addon'])
    except (ValueError, KeyError, TypeError, OSError):
        return None, ''


def setup(parent=None, testing=False):
    import tkinter as tk
    from tkinter import ttk, filedialog
    saved, addon = read_settings()
    path = Path(os.environ['CS2_ROOT']) if os.getenv('CS2_ROOT') else saved
    if not path or not (path / TEMPLATE).is_file():
        path = discover()
    if testing:
        if not path:
            raise ValueError('No CS2 templates found')
        configure(path)
        return addons(path)[0]
    if parent is None and path and path == saved and addon in addons(path):
        configure(path)
        return addon

    win = tk.Toplevel(parent) if parent else tk.Tk()
    win.title('SurfStudio-HammerMod   /   Setup')
    win.configure(bg='#10171e', padx=24, pady=18)
    win.columnconfigure(0, weight=1)
    selected = []
    folder = tk.StringVar(win, str(path or ''))
    choice = tk.StringVar(win, addon)
    def label(row, text, color='#eef3f5', size=10):
        widget = tk.Label(win, text=text, bg='#10171e', fg=color, justify='left',
                          font=('Segoe UI', size), wraplength=560)
        widget.grid(row=row, column=0, columnspan=2, sticky='w', pady=6)
        return widget
    label(0, 'SurfStudio-HammerMod   /   First steps', '#70ebbf', 16)
    label(1, '1    Confirm your Counter-Strike 2 installation')
    ttk.Entry(win, textvariable=folder, width=68).grid(row=2, column=0, sticky='ew')
    label(3, '2    Choose the addon open in Workshop Tools')
    combo = ttk.Combobox(win, state='readonly', textvariable=choice)
    combo.grid(row=4, column=0, sticky='ew')
    label(5, '3    Save your map in Hammer, then choose Edit / clip existing. Try Link map copy to keep the original intact. Leave SurfStudio running while editing.')
    status = label(6, '', '#ffb886')
    def refresh():
        p = Path(folder.get().strip())
        valid = (p / TEMPLATE).is_file()
        names = addons(p) if valid else []
        combo.configure(values=names)
        if choice.get() not in names:
            choice.set(names[0] if names else '')
        status.config(text=('Ready to edit.' if names else 'Create an addon in Workshop Tools, then click Refresh.') if valid else 'Browse to the CS2 folder with Workshop Tools installed.')
        return p
    def browse():
        name = filedialog.askdirectory(parent=win, title='Select the CS2 installation folder')
        if name:
            folder.set(name)
            refresh()
    def accept():
        p = refresh().resolve()
        try:
            configure(p)
            remember(p, choice.get())
        except (OSError, ValueError) as exc:
            status.config(text=str(exc))
            return
        selected.append(choice.get())
        win.destroy()
    ttk.Button(win, text='Browse…', command=browse).grid(row=2, column=1, padx=8)
    ttk.Button(win, text='Refresh', command=refresh).grid(row=4, column=1, padx=8)
    ttk.Button(win, text='Use this addon', command=accept).grid(row=7, column=0, sticky='w', pady=5)
    refresh()
    if parent:
        win.transient(parent)
        win.grab_set()
    win.wait_window(win)
    return selected[0] if selected else None
