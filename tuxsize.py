#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TuxSize — analisador de espaço em disco para Linux.
(Inspirado no TreeSize; "TreeSize" é marca da JAM Software GmbH, sem vínculo com este projeto.)

Uso:
    python3 tuxsize.py [PASTA]

Dependências: só a biblioteca padrão do Python 3.8+ e o tkinter
(Debian/Ubuntu: sudo apt install python3-tk | Fedora: sudo dnf install python3-tkinter
 | Arch: sudo pacman -S tk).

Licença: MIT (veja LICENSE).
"""

import csv
import grp
import heapq
import json
import math
import os
import pwd
import queue
import random
import shutil
import stat
import subprocess
import sys
import threading
import time
from datetime import datetime
from urllib.parse import quote

try:
    import tkinter as tk
    import tkinter.font as tkfont
    from tkinter import filedialog, messagebox, ttk
except ImportError:
    sys.stderr.write(
        "tkinter não encontrado / tkinter not found. Instale / install:\n"
        "  Debian/Ubuntu: sudo apt install python3-tk\n"
        "  Fedora:        sudo dnf install python3-tkinter\n"
        "  Arch:          sudo pacman -S tk\n"
    )
    sys.exit(1)

APP_NAME = "TuxSize"
APP_VERSION = "1.2.0"
APP_AUTHOR = "Caio Dantas"
GITHUB_URL = "https://github.com/caioz7/tuxsize"

CONFIG_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "tuxsize")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")

DEFAULT_CONFIG = {
    "theme": "dark",
    "lang": None,              # None = detectar pelo idioma do sistema
    "unit": "Auto",
    "size_mode": "size",       # size = tamanho dos arquivos | alloc = espaço ocupado em disco
    "same_fs": False,
    "excludes": ["/proc", "/sys", "/dev", "/run"],
    "max_children": 500,
    "top_count": 200,
    "fx_anim": True,
    "last_path": os.path.expanduser("~"),
    "geometry": "1280x800",
}

# ----------------------------------------------------------------------------
# Idiomas
# ----------------------------------------------------------------------------
LANGS = {"pt": "Português", "en": "English", "es": "Español"}
LANG = "pt"


def _(s):
    """Traduz um texto (as chaves são o texto em português)."""
    if LANG == "pt":
        return s
    return TR.get(LANG, {}).get(s, s)


def detect_lang():
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        v = os.environ.get(var, "")
        if v:
            code = v[:2].lower()
            return code if code in LANGS else "en"
    return "pt"


# ----------------------------------------------------------------------------
# Temas
# ----------------------------------------------------------------------------
CLASSIC_CHART = ["#4c8dff", "#22c55e", "#f59e0b", "#ef4444", "#a855f7", "#06b6d4",
                 "#ec4899", "#84cc16", "#f97316", "#14b8a6", "#6366f1", "#eab308"]

THEMES = {
    "dark": dict(bg="#1b1d21", panel="#24272c", fg="#e6e8eb", muted="#9198a1", border="#3a3f47",
                 heading="#2d3137", sel="#2f6fde", selfg="#ffffff", accent="#4c8dff",
                 track="#33373e", hover="#363b43", error="#ff6b6b", entry="#2b2f35",
                 disk_used="#4c8dff", disk_free="#33373e"),
    "light": dict(bg="#f4f5f7", panel="#ffffff", fg="#1f2328", muted="#656d76", border="#d0d7de",
                  heading="#eaeef2", sel="#0969da", selfg="#ffffff", accent="#0969da",
                  track="#e6e9ee", hover="#dde3ea", error="#cf222e", entry="#ffffff",
                  disk_used="#0969da", disk_free="#dfe4ea"),
    # Cyberpunk: neon ciano/magenta/amarelo sobre preto azulado
    "cyber": dict(bg="#07070f", panel="#0d0d1a", fg="#d9f9ff", muted="#7d84c4", border="#ff2bd6",
                  heading="#14142b", sel="#ff2bd6", selfg="#07070f", accent="#00f0ff", accentfg="#07070f",
                  track="#191935", hover="#1d1d40", error="#ff3860", entry="#10102a",
                  dirfg="#00f0ff", title="#00f0ff", subtitle="#f5ff3b", grid="#141432",
                  fx="neon", mono=True, icons="cyber", disk_used="#ff2bd6", disk_free="#191935",
                  disk_warn="#f5ff3b",
                  chart=["#00f0ff", "#ff2bd6", "#f5ff3b", "#39ff14", "#bf5af2", "#ff6b00",
                         "#00ffa3", "#ff3860", "#4d7cff", "#ffe600", "#ff00a0", "#7df9ff"]),
    # Midnight: escuro com vermelho sangue, brilho pulsando como batimento e gotas escorrendo
    "midnight": dict(bg="#0b0708", panel="#120a0c", fg="#f1e4e6", muted="#a3868b", border="#4a1118",
                     heading="#1c0f12", sel="#8b0a1a", selfg="#ffffff", accent="#c1121f",
                     track="#2a1418", hover="#22100f", error="#ff4d5e", entry="#170d10",
                     dirfg="#ff5c6c", title="#ff2e3f", subtitle="#c99aa1",
                     fx="blood", icons="midnight", disk_used="#c1121f", disk_free="#2a1418",
                     disk_warn="#ff4d5e", drip="#b0101e", drip_trail="#5c0a12",
                     chart=["#c1121f", "#e63946", "#9d0208", "#ff4d6d", "#6a040f", "#f28482",
                            "#d00000", "#ff758f", "#800f2f", "#ffb3c1", "#a4161a", "#ff0a54"]),
    # Garden: floresta — fundo verde-escuro, folhagem em verdes vivos e toques de madeira/musgo
    "garden": dict(bg="#0c1710", panel="#112018", fg="#e2f0e3", muted="#8eae93", border="#24412d",
                   heading="#172b1f", sel="#2e7d32", selfg="#ffffff", accent="#43a047",
                   track="#1c3425", hover="#18301f", error="#ff8a80", entry="#142619",
                   dirfg="#8fd18a", title="#9ee09a", subtitle="#a9c9a4", icons="garden",
                   disk_used="#4caf50", disk_free="#1c3425", disk_warn="#ffb74d",
                   chart=["#4caf50", "#8bc34a", "#c5e1a5", "#2e7d32", "#26a69a", "#a1887f",
                          "#cddc39", "#66bb6a", "#81c784", "#d7ccc8", "#00897b", "#dce775"]),
}
THEME_ORDER = ["dark", "light", "cyber", "midnight", "garden"]
THEME_LABELS = {"dark": "Escuro", "light": "Claro", "cyber": "Cyber", "midnight": "Midnight", "garden": "Garden"}

_THEME_DEFAULTS = dict(accentfg="#ffffff", dirfg=None, title=None, subtitle=None, grid=None, fx=None,
                       mono=False, icons="classic", chart=CLASSIC_CHART, disk_warn=None,
                       drip="#b0101e", drip_trail="#5c0a12")
for _t in THEMES.values():
    for _k, _v in _THEME_DEFAULTS.items():
        _t.setdefault(_k, _v)
    _t["dirfg"] = _t["dirfg"] or _t["fg"]
    _t["title"] = _t["title"] or _t["fg"]
    _t["subtitle"] = _t["subtitle"] or _t["muted"]
    _t["disk_warn"] = _t["disk_warn"] or _t["error"]

UNITS = ["B", "KB", "MB", "GB", "TB", "PB"]

# Caminhos que o app se recusa a excluir, mesmo se você pedir.
PROTECTED_PATHS = {
    "/", "/bin", "/boot", "/dev", "/etc", "/home", "/lib", "/lib32", "/lib64", "/libx32",
    "/media", "/mnt", "/opt", "/proc", "/root", "/run", "/sbin", "/srv", "/sys", "/tmp",
    "/usr", "/var", "/usr/bin", "/usr/lib", "/usr/lib64", "/usr/local", "/usr/sbin",
    "/usr/share", "/var/lib", "/var/log", "/var/cache",
    os.path.normpath(os.path.expanduser("~")),
}
SYSTEM_PREFIXES = ("/bin", "/boot", "/etc", "/lib", "/lib32", "/lib64", "/libx32", "/sbin", "/usr", "/var/lib", "/snap")
IS_ROOT = hasattr(os, "geteuid") and os.geteuid() == 0


# ----------------------------------------------------------------------------
# Utilitários
# ----------------------------------------------------------------------------
def _num(v, decimals):
    s = f"{v:,.{decimals}f}"
    if LANG in ("pt", "es"):
        s = s.replace(",", "§").replace(".", ",").replace("§", ".")
    return s


def fmt_size(n, unit="Auto"):
    n = max(0, n)
    if unit == "Auto":
        v, i = float(n), 0
        while v >= 1024 and i < len(UNITS) - 1:
            v /= 1024
            i += 1
        return f"{int(v)} B" if i == 0 else f"{_num(v, 1)} {UNITS[i]}"
    i = UNITS.index(unit)
    return f"{_num(n / 1024 ** i, 0 if i == 0 else 2)} {unit}"


def fmt_int(n):
    return _num(max(0, n), 0)


def fmt_time(ts):
    try:
        fmt = "%Y-%m-%d %H:%M" if LANG == "en" else "%d/%m/%Y %H:%M"
        return datetime.fromtimestamp(ts).strftime(fmt) if ts else ""
    except (OverflowError, OSError, ValueError):
        return ""


def disp(s):
    """Nomes com bytes inválidos em UTF-8 viram texto exibível (o Tk não aceita surrogates)."""
    return s.encode("utf-8", "surrogateescape").decode("utf-8", "replace")


def pct_bar(p, width=10):
    p = min(1.0, max(0.0, p))
    full = int(round(p * width))
    return "█" * full + "░" * (width - full)


def blend(c1, c2, t):
    """Mistura duas cores hex (#rrggbb): t=0 -> c1, t=1 -> c2."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def heartbeat(now, period=1.1):
    """Intensidade 0..1 no ritmo de um batimento (tum-tum ... pausa)."""
    ph = (now % period) / period
    return min(1.0, math.exp(-((ph - 0.06) / 0.045) ** 2) + 0.65 * math.exp(-((ph - 0.26) / 0.05) ** 2))


def icon_paths(sizes=(256, 128, 64, 48, 32)):
    """Arquivos PNG do ícone: ao lado do script (assets/) ou na pasta de instalação."""
    here = os.path.dirname(os.path.abspath(__file__))
    data = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    for d in (os.path.join(here, "assets"), os.path.join(data, "tuxsize", "assets")):
        found = [os.path.join(d, f"tuxsize-{n}.png") for n in sizes]
        found = [f for f in found if os.path.isfile(f)]
        if found:
            return found
    return []


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except (OSError, ValueError):
        pass
    return cfg


def save_config(cfg):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        tmp = CONFIG_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        os.replace(tmp, CONFIG_FILE)  # escrita atômica
        # Rodando com "sudo -E", o HOME é do usuário: não deixar arquivos dele com dono root.
        uid, gid = os.environ.get("SUDO_UID"), os.environ.get("SUDO_GID")
        if IS_ROOT and uid and gid:
            home = pwd.getpwuid(int(uid)).pw_dir
            if os.path.realpath(CONFIG_FILE).startswith(os.path.realpath(home) + os.sep):
                for pth in (CONFIG_DIR, CONFIG_FILE):
                    os.chown(pth, int(uid), int(gid))
    except (OSError, ValueError, KeyError):
        pass


def mount_points():
    """Pontos de montagem atuais (lidos de /proc/self/mounts)."""
    pts = set()
    try:
        with open("/proc/self/mounts", encoding="utf-8", errors="surrogateescape") as f:
            for line in f:
                parts = line.split()
                if len(parts) > 1:
                    mp = parts[1]
                    for esc, ch in (("\\040", " "), ("\\011", "\t"), ("\\012", "\n"), ("\\134", "\\")):
                        mp = mp.replace(esc, ch)
                    pts.add(os.path.normpath(mp))
    except OSError:
        pass
    return pts


def mount_of(path, mounts=None):
    """Ponto de montagem que contém o caminho."""
    p = os.path.normpath(os.path.abspath(path))
    best = "/"
    for m in (mounts if mounts is not None else mount_points()):
        if (p == m or p.startswith(m.rstrip("/") + "/")) and len(m) > len(best):
            best = m
    return best


def delete_block_reason(path, mounts=None):
    """Retorna o motivo de bloqueio da exclusão, ou None se for permitido."""
    p = os.path.normpath(path)
    if p in PROTECTED_PATHS:
        return _("caminho protegido do sistema")
    if os.path.dirname(p) == "/home":
        return _("pasta pessoal de um usuário")
    if IS_ROOT and any(p == s or p.startswith(s + "/") for s in SYSTEM_PREFIXES):
        return _("arquivo de sistema (o app está rodando como root)")
    mounts = mount_points() if mounts is None else mounts
    if p in mounts:
        return _("é um ponto de montagem (desmonte antes)")
    if os.path.isdir(p) and not os.path.islink(p) and any(m.startswith(p + "/") for m in mounts):
        return _("contém outro disco/partição montado dentro (a exclusão apagaria dados dele)")
    return None


def rename_block_reason(path, mounts=None):
    """Motivo pelo qual um item NÃO pode ser renomeado, ou None. Mais rígido que a exclusão:
    pastas do sistema operacional nunca são renomeadas, nem com o app rodando como root."""
    p = os.path.normpath(path)
    top = os.path.dirname(p) == "/"
    sysdirs = SYSTEM_PREFIXES + ("/proc", "/sys", "/dev", "/run", "/root", "/srv", "/opt", "/media", "/mnt")
    if p == "/" or top or p in PROTECTED_PATHS or os.path.dirname(p) == "/home":
        return _("pasta do sistema operacional")
    if any(p == d or p.startswith(d + "/") for d in sysdirs):
        return _("pasta do sistema operacional")
    return delete_block_reason(p, mounts)


# ----------------------------------------------------------------------------
# Modelo e varredura
# ----------------------------------------------------------------------------
class Node:
    __slots__ = ("name", "parent", "is_dir", "is_link", "size", "alloc", "files", "dirs",
                 "mtime", "children", "iid", "error")

    def __init__(self, name, parent, is_dir, size=0, alloc=0, mtime=0.0, is_link=False):
        self.name = name
        self.parent = parent
        self.is_dir = is_dir
        self.is_link = is_link
        self.size = size      # tamanho aparente (st_size)
        self.alloc = alloc    # espaço alocado em disco (st_blocks * 512)
        self.files = 0 if is_dir else 1
        self.dirs = 0
        self.mtime = mtime
        self.children = [] if is_dir else None
        self.iid = None
        self.error = None

    @property
    def path(self):
        parts, n = [], self
        while n is not None:
            parts.append(n.name)
            n = n.parent
        return os.path.join(*reversed(parts))

    def depth(self):
        d, n = 0, self.parent
        while n is not None:
            d += 1
            n = n.parent
        return d


class Cancelled(Exception):
    pass


def iter_nodes(root):
    stack = [root]
    while stack:
        n = stack.pop()
        yield n
        if n.children:
            stack.extend(n.children)


def scan_tree(root_path, opts, cancel, report=None):
    """Varre root_path de forma iterativa (sem recursão). Não segue symlinks e
    conta hardlinks uma única vez. Retorna (raiz, total_de_itens)."""
    root_path = os.path.abspath(root_path)
    st = os.stat(root_path)
    root = Node(root_path, None, True, alloc=st.st_blocks * 512, mtime=st.st_mtime)
    root_dev = st.st_dev
    excludes = {os.path.normpath(p) for p in opts.get("excludes", []) if p.strip()}
    same_fs = opts.get("same_fs", False)
    seen_inodes = set()
    stack = [(root, root_path)]
    order = []
    count = 0
    last_report = time.monotonic()

    while stack:
        node, path = stack.pop()
        order.append(node)
        try:
            it = os.scandir(path)
        except OSError as e:
            node.error = e.strerror or str(e)
            continue
        with it:
            for entry in it:
                if cancel.is_set():
                    raise Cancelled()
                count += 1
                try:
                    est = entry.stat(follow_symlinks=False)
                except OSError:
                    continue
                mode = est.st_mode
                if stat.S_ISDIR(mode):
                    cpath = entry.path
                    if cpath in excludes or (same_fs and est.st_dev != root_dev):
                        continue
                    child = Node(entry.name, node, True, alloc=est.st_blocks * 512, mtime=est.st_mtime)
                    stack.append((child, cpath))
                else:
                    is_link = stat.S_ISLNK(mode)
                    size, alloc = est.st_size, est.st_blocks * 512
                    if est.st_nlink > 1 and not is_link:
                        key = (est.st_dev, est.st_ino)
                        if key in seen_inodes:
                            size = alloc = 0
                        else:
                            seen_inodes.add(key)
                    child = Node(entry.name, node, False, size, alloc, est.st_mtime, is_link)
                node.children.append(child)
                if report and count % 500 == 0:
                    now = time.monotonic()
                    if now - last_report > 0.12:
                        report(count, path)
                        last_report = now

    # Agrega de baixo para cima (filhos sempre vêm depois do pai em `order`).
    for node in reversed(order):
        for c in node.children:
            node.size += c.size
            node.alloc += c.alloc
            if c.is_dir:
                node.files += c.files
                node.dirs += c.dirs + 1
            else:
                node.files += 1
            if c.mtime > node.mtime:
                node.mtime = c.mtime
    return root, count


# ----------------------------------------------------------------------------
# Exclusão
# ----------------------------------------------------------------------------
def remove_path(path):
    if os.path.islink(path) or not os.path.isdir(path):
        os.remove(path)
        return
    errors = []

    def _err(func, p, exc):
        e = exc[1] if isinstance(exc, tuple) else exc
        errors.append(f"{disp(p)}: {getattr(e, 'strerror', None) or e}")

    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=_err)
    else:
        shutil.rmtree(path, onerror=_err)
    if errors:
        raise OSError(_("{n} item(ns) não removido(s). Ex.: {ex}").format(n=len(errors), ex=errors[0]))


def _freedesktop_trash(path):
    base_dir = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "Trash")
    files_dir, info_dir = os.path.join(base_dir, "files"), os.path.join(base_dir, "info")
    os.makedirs(files_dir, exist_ok=True)
    os.makedirs(info_dir, exist_ok=True)
    if os.lstat(path).st_dev != os.stat(files_dir).st_dev:
        raise OSError(_("item está em outro disco/partição que a Lixeira; use exclusão permanente "
                        "ou instale o 'gio' (glib2) / 'trash-cli'"))
    base = os.path.basename(path.rstrip("/"))
    name, i = base, 1
    while os.path.lexists(os.path.join(files_dir, name)) or os.path.lexists(os.path.join(info_dir, name + ".trashinfo")):
        i += 1
        name = f"{base}.{i}"
    info_path = os.path.join(info_dir, name + ".trashinfo")
    with open(info_path, "w", encoding="utf-8", errors="surrogateescape") as f:
        f.write("[Trash Info]\n")
        f.write(f"Path={quote(os.path.abspath(path).encode('utf-8', 'surrogateescape'))}\n")
        f.write(f"DeletionDate={datetime.now().strftime('%Y-%m-%dT%H:%M:%S')}\n")
    try:
        os.rename(path, os.path.join(files_dir, name))
    except OSError:
        os.remove(info_path)
        raise


def move_to_trash(path):
    """Usa gio ou trash-cli (suportam lixeira em outras partições); senão, implementação própria."""
    errors = []
    for cmd in (["gio", "trash", "--"], ["trash-put", "--"]):
        if shutil.which(cmd[0]):
            r = subprocess.run(cmd + [path], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            if r.returncode == 0 and not os.path.lexists(path):
                return
            errors.append(r.stderr.decode("utf-8", "replace").strip() or f"{cmd[0]}: {r.returncode}")
    try:
        _freedesktop_trash(path)
    except OSError as e:
        errors.append(str(e))
        raise OSError(" | ".join(errors)) from e


# ----------------------------------------------------------------------------
# Interface
# ----------------------------------------------------------------------------
class App:
    COLS = ("size", "pct", "files", "dirs", "mtime")

    def __init__(self, root, initial_path=None):
        global LANG
        self.root = root
        self.cfg = load_config()
        LANG = self.cfg.get("lang") or detect_lang()
        if LANG not in LANGS:
            LANG = "pt"
        self.cfg["lang"] = LANG

        # Ícone da janela (vários tamanhos; o gerenciador de janelas escolhe o melhor)
        self.app_icons = []
        for f in icon_paths():
            try:
                self.app_icons.append(tk.PhotoImage(file=f))
            except tk.TclError:
                pass
        if self.app_icons:
            try:
                self.root.iconphoto(True, *self.app_icons)
            except tk.TclError:
                pass

        self.q = queue.Queue()
        self.cancel = threading.Event()
        self.busy = None
        self.scan_root = None
        self.view_root = None
        self.items = {}        # iid -> Node (árvore principal)
        self.top_items = {}    # iid -> Node (maiores arquivos)
        self.iid_seq = 0
        self.sort_key, self.sort_desc = "size", True
        self.top_dirty = self.types_dirty = True
        self.menus, self.text_widgets = [], []
        self._fx_job = None
        self._scan_y = 0
        self._pulse = []       # (canvas, item, cor_base, cor_fundo, fade_pico, fade_repouso)
        self._drips = []

        theme = self.cfg.get("theme")
        self.theme_var = tk.StringVar(value=theme if theme in THEMES else "dark")   # tema aplicado (inclui prévia)
        self.theme_committed = tk.StringVar(value=self.theme_var.get())                # tema escolhido de fato
        self._theme_pending, self._theme_job = None, None
        self.unit_var = tk.StringVar(value=self.cfg["unit"])
        self.mode_var = tk.StringVar(value=self.cfg["size_mode"])
        self.lang_var = tk.StringVar(value=LANG)
        self.path_var = tk.StringVar(value=initial_path or self.cfg["last_path"])
        self.top_filter = tk.StringVar()
        self.top_count = tk.StringVar(value=str(self.cfg["top_count"]))

        root.geometry(self.cfg.get("geometry", "1280x800"))
        root.minsize(980, 600)

        base = tkfont.nametofont("TkDefaultFont")
        self.font_bold = base.copy()
        self.font_bold.configure(weight="bold")
        self.font_header = base.copy()
        self.font_header.configure(size=int(base.cget("size") * 1.35) if base.cget("size") > 0 else 13, weight="bold")
        self.font_link = base.copy()
        self.font_link.configure(underline=True)
        mono = tkfont.nametofont("TkFixedFont")
        self.font_mono_header = mono.copy()
        self.font_mono_header.configure(size=self.font_header.cget("size"), weight="bold")
        self.font_mono_bold = mono.copy()
        self.font_mono_bold.configure(weight="bold")
        self.font_heading = tkfont.nametofont("TkHeadingFont")
        self.rowh = base.metrics("linespace") + 10

        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        self._make_icons()
        self._build_ui()
        self._bind_keys()
        self.apply_theme()

        root.protocol("WM_DELETE_WINDOW", self.on_close)
        root.after(80, self._poll)
        if initial_path:
            root.after(150, self.start_scan)

    # ---------------- construção da UI ----------------
    def _t(self):
        return THEMES[self.theme_var.get()]

    def _theme_label(self, key):
        return _(THEME_LABELS.get(key, key))

    def _build_ui(self):
        self.menus, self.text_widgets, self._pulse, self._drips = [], [], [], []
        self.root.title(_("{app} — espaço em disco").format(app=APP_NAME) + ("   [ROOT]" if IS_ROOT else ""))
        self._build_menu()
        self._build_toolbar()
        self._build_footer()
        self._build_body()
        self._update_headings()

    def _make_icons(self):
        def mk(rects):
            im = tk.PhotoImage(width=16, height=16)
            for color, box in rects:
                im.put("{%s}" % color, to=box)
            return im

        def folder(tab, body, stripe):
            return mk([(tab, (1, 2, 7, 5)), (body, (1, 4, 15, 14)), (stripe, (1, 6, 15, 7))])

        def outline_folder(tab, line, inner, mark, mark_box):
            return mk([(tab, (1, 2, 7, 5)), (line, (1, 4, 15, 14)), (inner, (2, 6, 14, 13)), (mark, mark_box)])

        def doc(border, inner, l1, l2, l3):
            return mk([(border, (3, 1, 13, 15)), (inner, (4, 2, 12, 14)),
                       (l1, (6, 5, 11, 6)), (l2, (6, 8, 11, 9)), (l3, (6, 11, 10, 12))])

        def link(border, inner):
            return mk([(border, (3, 1, 13, 15)), (inner, (4, 2, 12, 14)), (border, (6, 7, 11, 9))])

        # (pasta, pasta_com_erro, arquivo, link)
        self.icon_sets = {
            "classic": (folder("#c98f22", "#e8b04a", "#f3c867"), folder("#aa3333", "#d9534f", "#ee8888"),
                        doc("#8a8f98", "#ffffff", "#9aa4b2", "#9aa4b2", "#9aa4b2"), link("#3b82f6", "#dbeafe")),
            "cyber": (outline_folder("#ff2bd6", "#00f0ff", "#0d0d1a", "#00f0ff", (4, 9, 12, 10)),
                      outline_folder("#ff3860", "#ff3860", "#0d0d1a", "#ff3860", (7, 7, 9, 11)),
                      doc("#f5ff3b", "#0d0d1a", "#00f0ff", "#ff2bd6", "#00f0ff"), link("#bf5af2", "#0d0d1a")),
            "midnight": (folder("#6a040f", "#c1121f", "#e63946"), folder("#555555", "#777777", "#999999"),
                         doc("#c1121f", "#1c0f12", "#e63946", "#9d0208", "#e63946"), link("#ff4d6d", "#1c0f12")),
            "garden": (folder("#2e6b30", "#66bb6a", "#a5d6a7"), folder("#8d3b2f", "#d9534f", "#ee8888"),
                       doc("#6fa36a", "#172b1f", "#9ccc65", "#66bb6a", "#9ccc65"), link("#26a69a", "#123b35")),
        }

    def _menu(self, parent, **kw):
        m = tk.Menu(parent, tearoff=False, **kw)
        self.menus.append(m)
        return m

    def _build_menu(self):
        mb = self._menu(self.root)
        f = self._menu(mb)
        f.add_command(label=_("Escolher pasta…"), accelerator="Ctrl+O", command=self.choose_folder)
        f.add_command(label=_("Escanear"), accelerator="Enter", command=self.start_scan)
        f.add_command(label=_("Reescanear tudo"), accelerator="Ctrl+R", command=self.rescan_all)
        f.add_separator()
        f.add_command(label=_("Exportar pastas para CSV…"), command=self.export_csv)
        f.add_separator()
        f.add_command(label=_("Sair"), accelerator="Ctrl+Q", command=self.on_close)
        mb.add_cascade(label=_("Arquivo"), menu=f)

        v = self._menu(mb)
        v.add_cascade(label=_("Tema"), menu=self._make_theme_menu(v))
        v.add_separator()
        for u in ["Auto"] + UNITS[:5]:
            v.add_radiobutton(label=_("Unidade: {u}").format(u=u), variable=self.unit_var, value=u,
                              command=self.on_unit_change)
        v.add_separator()
        v.add_radiobutton(label=_("Tamanho dos arquivos (aparente)"), variable=self.mode_var, value="size",
                          command=self.on_mode_change)
        v.add_radiobutton(label=_("Espaço ocupado em disco (alocado)"), variable=self.mode_var, value="alloc",
                          command=self.on_mode_change)
        mb.add_cascade(label=_("Exibir"), menu=v)

        t = self._menu(mb)
        t.add_command(label=_("Opções…"), command=self.open_options)
        lang_menu = self._menu(t)
        for code, name in LANGS.items():
            lang_menu.add_radiobutton(label=name, variable=self.lang_var, value=code,
                                      command=lambda: self.set_language(self.lang_var.get()))
        t.add_cascade(label=_("Idioma") + " / Language", menu=lang_menu)
        mb.add_cascade(label=_("Ferramentas"), menu=t)

        h = self._menu(mb)
        h.add_command(label=_("Atalhos"), command=self.show_shortcuts)
        h.add_command(label=_("Sobre o {app}").format(app=APP_NAME), command=self.show_about)
        mb.add_cascade(label=_("Ajuda"), menu=h)
        self.root.configure(menu=mb)

        # menu de contexto
        c = self._menu(self.root)
        c.add_command(label=_("Abrir"), command=self.open_selected)
        c.add_command(label=_("Mostrar no gerenciador de arquivos"), command=self.reveal_in_fm)
        c.add_command(label=_("Abrir terminal aqui"), command=self.open_terminal)
        c.add_separator()
        c.add_command(label=_("Renomear"), accelerator="F2", command=self.rename_selected)
        c.add_command(label=_("Copiar nome"), command=self.copy_name)
        c.add_command(label=_("Copiar caminho"), command=self.copy_path)
        c.add_command(label=_("Copiar diretório pai"), command=self.copy_parent_dir)
        c.add_separator()
        c.add_command(label=_("Entrar nesta pasta"), accelerator="Enter", command=self.zoom_in)
        c.add_command(label=_("Subir um nível"), accelerator="Backspace", command=self.go_up)
        c.add_command(label=_("Reescanear"), accelerator="F5", command=self.rescan_selected)
        c.add_separator()
        c.add_command(label=_("Mover para a Lixeira"), accelerator="Del", command=lambda: self.delete_selected(False))
        c.add_command(label=_("Excluir permanentemente"), accelerator="Shift+Del",
                      command=lambda: self.delete_selected(True))
        c.add_separator()
        c.add_command(label=_("Propriedades"), accelerator="Alt+Enter", command=self.show_properties)
        self.ctx = c

    def _build_toolbar(self):
        tb = ttk.Frame(self.root, padding=(10, 8, 10, 6))
        tb.pack(side="top", fill="x")
        ttk.Button(tb, text=_("Pasta…"), command=self.choose_folder).pack(side="left")
        self.path_entry = ttk.Entry(tb, textvariable=self.path_var)
        self.path_entry.pack(side="left", fill="x", expand=True, padx=6, ipady=3)
        self.path_entry.bind("<Return>", lambda e: self.start_scan())
        self.btn_scan = ttk.Button(tb, text=_("Escanear"), style="Accent.TButton", command=self.start_scan)
        self.btn_scan.pack(side="left")
        self.btn_up = ttk.Button(tb, text="▲ " + _("Subir"), command=self.go_up)
        self.btn_up.pack(side="left", padx=(6, 0))
        self.btn_rescan = ttk.Button(tb, text="⟳ " + _("Reescanear"), command=self.rescan_all)
        self.btn_rescan.pack(side="left", padx=(6, 0))
        ttk.Label(tb, text=_("Unidade")).pack(side="left", padx=(14, 4))
        cb = ttk.Combobox(tb, textvariable=self.unit_var, values=["Auto"] + UNITS[:5], width=6, state="readonly")
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self.on_unit_change())
        self.btn_theme = ttk.Menubutton(tb, text="◐", width=14, direction="below")
        self.btn_theme["menu"] = self._make_theme_menu(self.btn_theme)
        self.btn_theme.pack(side="left", padx=(8, 0))

    def _build_footer(self):
        ft = ttk.Frame(self.root, padding=(10, 2, 10, 8))
        ft.pack(side="bottom", fill="x")
        row = ttk.Frame(ft)
        row.pack(fill="x")
        self.status = ttk.Label(row, text=_("Escolha uma pasta e clique em Escanear."), style="Muted.TLabel",
                                anchor="w")
        self.status.pack(side="left", fill="x", expand=True)
        self.btn_stop = ttk.Button(row, text=_("Parar"), command=self.stop)
        self.progress = ttk.Progressbar(row, mode="indeterminate", length=180)
        self.disk_canvas = tk.Canvas(ft, height=30, highlightthickness=0, bd=0)
        self.disk_canvas.pack(fill="x", pady=(6, 0))
        self.disk_canvas.bind("<Configure>", lambda e: self._draw_disk())

    def _make_tree(self, parent, columns, headings, widths, show="tree headings"):
        frame = ttk.Frame(parent)
        tv = ttk.Treeview(frame, columns=columns, show=show, selectmode="extended")
        ys = ttk.Scrollbar(frame, orient="vertical", command=tv.yview)
        xs = ttk.Scrollbar(frame, orient="horizontal", command=tv.xview)
        tv.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
        tv.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        xs.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        for col, (text, anchor), (w, stretch) in zip(columns, headings, widths):
            tv.heading(col, text=text, anchor=anchor)
            tv.column(col, width=w, anchor=anchor, stretch=stretch)
        return frame, tv

    def _build_body(self):
        pw = ttk.Panedwindow(self.root, orient="horizontal")
        pw.pack(side="top", fill="both", expand=True, padx=10, pady=(0, 4))
        left = ttk.Frame(pw)
        right = ttk.Frame(pw, style="Panel.TFrame")
        pw.add(left, weight=3)
        pw.add(right, weight=2)

        self.header = ttk.Label(left, text=_("Nenhuma pasta escaneada"), style="Header.TLabel", anchor="w")
        self.header.pack(fill="x", pady=(4, 0))
        self.subheader = ttk.Label(left, text="", style="Sub.TLabel", anchor="w")
        self.subheader.pack(fill="x", pady=(0, 6))

        self.nb = ttk.Notebook(left)
        self.nb.pack(fill="both", expand=True)

        # Aba: árvore
        f1, self.tree = self._make_tree(
            self.nb, self.COLS,
            [("", "e"), ("", "w"), ("", "e"), ("", "e"), ("", "w")],
            [(110, False), (170, False), (90, False), (80, False), (130, False)])
        self.tree.heading("#0", anchor="w", command=lambda: self.sort_by("name"))
        self.tree.column("#0", width=360, stretch=True)
        for c in self.COLS:
            self.tree.heading(c, command=lambda c=c: self.sort_by(c))
        self.nb.add(f1, text="  " + _("Árvore de pastas") + "  ")

        # Aba: maiores arquivos
        f2 = ttk.Frame(self.nb)
        bar = ttk.Frame(f2, padding=(0, 6))
        bar.pack(fill="x")
        ttk.Label(bar, text=_("Filtrar nome:")).pack(side="left")
        e = ttk.Entry(bar, textvariable=self.top_filter, width=28)
        e.pack(side="left", padx=6)
        e.bind("<Return>", lambda ev: self.refresh_top())
        ttk.Label(bar, text=_("Quantidade:")).pack(side="left", padx=(10, 4))
        ttk.Spinbox(bar, from_=10, to=10000, increment=50, textvariable=self.top_count, width=7).pack(side="left")
        ttk.Button(bar, text=_("Atualizar"), command=self.refresh_top).pack(side="left", padx=8)
        tf, self.top_tree = self._make_tree(
            f2, ("size", "pct", "mtime", "path"),
            [(_("Tamanho"), "e"), (_("% do total"), "w"), (_("Modificado"), "w"), (_("Pasta"), "w")],
            [(110, False), (190, False), (130, False), (420, True)])
        self.top_tree.heading("#0", text=_("Arquivo"), anchor="w")
        self.top_tree.column("#0", width=280, stretch=True)
        tf.pack(fill="both", expand=True)
        self.nb.add(f2, text="  " + _("Maiores arquivos") + "  ")

        # Aba: tipos
        f3, self.types_tree = self._make_tree(
            self.nb, ("ext", "size", "pct", "count"),
            [(_("Extensão"), "w"), (_("Tamanho"), "e"), (_("% do total"), "w"), (_("Arquivos"), "e")],
            [(200, True), (120, False), (190, False), (110, False)], show="headings")
        self.nb.add(f3, text="  " + _("Tipos de arquivo") + "  ")
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self._refresh_active_tab())

        # Painel direito: gráfico
        self.chart = tk.Canvas(right, highlightthickness=0, bd=0)
        self.chart.pack(fill="both", expand=True)
        self.chart.bind("<Configure>", lambda e: self._draw_chart())

        self.tree.bind("<<TreeviewOpen>>", self._on_open)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.top_tree.bind("<<TreeviewSelect>>", self._on_select)
        for tv in (self.tree, self.top_tree):
            tv.bind("<Button-3>", self._on_right_click)
            tv.bind("<Delete>", lambda e: self.delete_selected(False))
            tv.bind("<Shift-Delete>", lambda e: self.delete_selected(True))
            tv.bind("<F5>", lambda e: self.rescan_selected())
            tv.bind("<F2>", lambda e: self.rename_selected())
            tv.bind("<BackSpace>", lambda e: self.go_up())
            tv.bind("<Alt-Return>", lambda e: self.show_properties())
        self.tree.bind("<Return>", lambda e: self.zoom_in())
        self.top_tree.bind("<Double-1>", lambda e: self.reveal_selected_top())
        self.top_tree.bind("<Return>", lambda e: self.reveal_selected_top())

    def _bind_keys(self):
        r = self.root
        r.bind("<Control-o>", lambda e: self.choose_folder())
        r.bind("<Control-r>", lambda e: self.rescan_all())
        r.bind("<Control-t>", lambda e: self.toggle_theme())
        r.bind("<Control-q>", lambda e: self.on_close())
        r.bind("<Escape>", lambda e: self.stop())

    # ---------------- idioma ----------------
    def set_language(self, lang):
        global LANG
        if lang == LANG or lang not in LANGS:
            return
        if self.busy:
            messagebox.showinfo(APP_NAME, _("Aguarde a operação atual terminar."), parent=self.root)
            self.lang_var.set(LANG)
            return
        LANG = lang
        self.cfg["lang"] = lang
        save_config(self.cfg)
        try:
            tab = self.nb.index(self.nb.select())
        except tk.TclError:
            tab = 0
        for n in self.items.values():
            n.iid = None
        self.items, self.top_items = {}, {}
        self._stop_fx()
        for w in self.root.winfo_children():
            w.destroy()
        self._build_ui()
        self.apply_theme()
        self.top_dirty = self.types_dirty = True
        self.nb.select(tab)
        self._mark_dirty()

    # ---------------- tema ----------------
    def toggle_theme(self):
        """Alterna em ciclo entre os temas (Ctrl+T)."""
        cur = self.theme_committed.get()
        nxt = THEME_ORDER[(THEME_ORDER.index(cur) + 1) % len(THEME_ORDER)] if cur in THEME_ORDER else "dark"
        self.set_theme(nxt)

    def set_theme(self, key):
        """Escolhe o tema de forma definitiva."""
        if key not in THEMES:
            return
        self.theme_committed.set(key)
        if self.theme_var.get() != key:
            self.theme_var.set(key)
            self.apply_theme()

    def _make_theme_menu(self, parent):
        """Lista de temas: passar o mouse (ou as setas) mostra uma prévia; clicar confirma;
        fechar o menu sem clicar volta ao tema anterior."""
        m = self._menu(parent)
        for key in THEME_ORDER:
            m.add_radiobutton(label=self._theme_label(key), variable=self.theme_committed, value=key,
                              command=lambda k=key: self.set_theme(k))
        m.bind("<<MenuSelect>>", lambda e, mm=m: self._theme_hover(mm))
        m.bind("<Unmap>", lambda e: self._theme_menu_closed())
        return m

    def _theme_hover(self, menu):
        try:
            idx = menu.index("active")
        except tk.TclError:
            idx = None
        self._theme_pending = THEME_ORDER[idx] if isinstance(idx, int) and 0 <= idx < len(THEME_ORDER) else None
        self._theme_schedule(40)

    def _theme_menu_closed(self):
        self._theme_pending = None
        self._theme_schedule(90)   # dá tempo de um clique confirmar o tema antes de reverter

    def _theme_schedule(self, ms):
        if self._theme_job is not None:
            try:
                self.root.after_cancel(self._theme_job)
            except tk.TclError:
                pass
        self._theme_job = self.root.after(ms, self._theme_apply_pending)

    def _theme_apply_pending(self):
        self._theme_job = None
        target = self._theme_pending or self.theme_committed.get()
        if target in THEMES and target != self.theme_var.get():
            self.theme_var.set(target)
            self.apply_theme()

    def apply_theme(self):
        t = self._t()
        self.cfg["theme"] = self.theme_var.get()
        mono = t["mono"]
        s = self.style
        s.configure(".", background=t["bg"], foreground=t["fg"], fieldbackground=t["entry"],
                    bordercolor=t["border"], lightcolor=t["bg"], darkcolor=t["bg"], troughcolor=t["track"],
                    selectbackground=t["sel"], selectforeground=t["selfg"], insertcolor=t["fg"],
                    focuscolor=t["accent"], arrowcolor=t["fg"])
        s.configure("TFrame", background=t["bg"])
        s.configure("Panel.TFrame", background=t["panel"])
        s.configure("TLabel", background=t["bg"], foreground=t["fg"])
        s.configure("Header.TLabel", background=t["bg"], foreground=t["title"],
                    font=self.font_mono_header if mono else self.font_header)
        s.configure("Muted.TLabel", background=t["bg"], foreground=t["muted"])
        s.configure("Sub.TLabel", background=t["bg"], foreground=t["subtitle"])
        s.configure("Link.TLabel", background=t["bg"], foreground=t["accent"], font=self.font_link)
        s.configure("TButton", background=t["panel"], foreground=t["fg"], bordercolor=t["border"],
                    lightcolor=t["panel"], darkcolor=t["panel"], padding=(10, 4), relief="flat")
        s.map("TButton", background=[("disabled", t["bg"]), ("pressed", t["sel"]), ("active", t["hover"])],
              foreground=[("disabled", t["muted"]), ("pressed", t["selfg"])])
        s.configure("Accent.TButton", background=t["accent"], foreground=t["accentfg"],
                    font=self.font_mono_bold if mono else self.font_heading,
                    lightcolor=t["accent"], darkcolor=t["accent"], bordercolor=t["accent"])
        s.map("Accent.TButton", background=[("disabled", t["track"]), ("active", t["sel"])],
              foreground=[("disabled", t["muted"]), ("active", t["selfg"])])
        s.configure("Treeview", background=t["panel"], fieldbackground=t["panel"], foreground=t["fg"],
                    bordercolor=t["border"], lightcolor=t["panel"], darkcolor=t["panel"], rowheight=self.rowh)
        s.map("Treeview", background=[("selected", t["sel"])], foreground=[("selected", t["selfg"])])
        s.configure("Treeview.Heading", background=t["heading"], foreground=t["fg"], bordercolor=t["border"],
                    lightcolor=t["heading"], darkcolor=t["heading"], relief="flat", padding=(6, 5),
                    font=self.font_mono_bold if mono else self.font_heading)
        s.map("Treeview.Heading", background=[("active", t["hover"])])
        s.configure("TNotebook", background=t["bg"], bordercolor=t["border"], lightcolor=t["bg"], darkcolor=t["bg"])
        s.configure("TNotebook.Tab", background=t["bg"], foreground=t["muted"], padding=(12, 6),
                    bordercolor=t["border"], lightcolor=t["bg"], darkcolor=t["bg"])
        s.map("TNotebook.Tab", background=[("selected", t["panel"])], foreground=[("selected", t["fg"])],
              lightcolor=[("selected", t["panel"])])
        for w in ("TEntry", "TCombobox", "TSpinbox"):
            s.configure(w, fieldbackground=t["entry"], foreground=t["fg"], background=t["panel"],
                        bordercolor=t["border"], lightcolor=t["entry"], darkcolor=t["entry"],
                        insertcolor=t["fg"], arrowcolor=t["fg"])
        s.map("TCombobox", fieldbackground=[("readonly", t["entry"])], foreground=[("readonly", t["fg"])],
              selectbackground=[("readonly", t["entry"])], selectforeground=[("readonly", t["fg"])],
              background=[("active", t["hover"])])
        s.configure("TCheckbutton", background=t["bg"], foreground=t["fg"], indicatorbackground=t["entry"])
        s.map("TCheckbutton", background=[("active", t["bg"])],
              indicatorbackground=[("selected", t["accent"])], indicatorforeground=[("selected", "#ffffff")])
        for o in ("Vertical", "Horizontal"):
            s.configure(f"{o}.TScrollbar", background=t["heading"], troughcolor=t["bg"], bordercolor=t["bg"],
                        lightcolor=t["heading"], darkcolor=t["heading"], arrowcolor=t["muted"])
        s.map("TScrollbar", background=[("active", t["hover"])])
        s.configure("Horizontal.TProgressbar", background=t["accent"], troughcolor=t["track"],
                    bordercolor=t["border"], lightcolor=t["accent"], darkcolor=t["accent"])
        s.configure("TPanedwindow", background=t["bg"])
        s.configure("Sash", sashthickness=6, gripcount=0, background=t["bg"])

        self.root.configure(bg=t["bg"])
        for opt, val in (("background", t["entry"]), ("foreground", t["fg"]),
                         ("selectBackground", t["sel"]), ("selectForeground", t["selfg"])):
            self.root.option_add(f"*TCombobox*Listbox.{opt}", val)
        for m in self.menus:
            m.configure(bg=t["panel"], fg=t["fg"], activebackground=t["sel"], activeforeground=t["selfg"],
                        selectcolor=t["fg"], disabledforeground=t["muted"], relief="flat", bd=1)
        for w in self.text_widgets:
            if w.winfo_exists():
                w.configure(bg=t["entry"], fg=t["fg"], insertbackground=t["fg"], highlightbackground=t["border"])
        self.chart.configure(bg=t["panel"])
        self.disk_canvas.configure(bg=t["bg"])
        for tv in (self.tree, self.top_tree, self.types_tree):
            tv.tag_configure("error", foreground=t["error"])
            tv.tag_configure("other", foreground=t["muted"])
            tv.tag_configure("dir", foreground=t["dirfg"])
        s.configure("TMenubutton", background=t["panel"], foreground=t["fg"], bordercolor=t["border"],
                    lightcolor=t["panel"], darkcolor=t["panel"], arrowcolor=t["fg"], padding=(10, 4),
                    relief="flat", font=self.font_mono_bold if t["mono"] else self.font_heading)
        s.map("TMenubutton", background=[("active", t["hover"]), ("pressed", t["hover"])],
              foreground=[("disabled", t["muted"])])
        self.btn_theme.configure(text="◐ " + self._theme_label(self.theme_var.get()))
        if self.view_root:                     # troca os ícones das linhas já exibidas
            self._rebuild(keep_open=True)
            self.top_dirty = True
            self._refresh_active_tab()
        self._draw_chart()
        self._draw_disk()
        self._stop_fx()
        self._start_fx()

    # ---------------- helpers de exibição ----------------
    def _sz(self, n):
        return n.alloc if self.mode_var.get() == "alloc" else n.size

    def _values(self, n):
        sz = self._sz(n)
        if n is self.view_root or n.parent is None:
            p = 1.0
        else:
            ps = self._sz(n.parent)
            p = sz / ps if ps > 0 else 0.0
        unit = self.unit_var.get()
        return (fmt_size(sz, unit), f"{pct_bar(p)} {_num(p * 100, 1)}%",
                fmt_int(n.files) if n.is_dir else "", fmt_int(n.dirs) if n.is_dir else "",
                fmt_time(n.mtime))

    def _icon(self, n):
        folder, folder_err, file_, link = self.icon_sets[self._t()["icons"]]
        if n.is_dir:
            return folder_err if n.error else folder
        return link if n.is_link else file_

    def _sorted(self, children):
        keyf = {
            "name": lambda n: n.name.lower(),
            "size": self._sz, "pct": self._sz,
            "files": lambda n: n.files, "dirs": lambda n: n.dirs,
            "mtime": lambda n: n.mtime,
        }[self.sort_key]
        return sorted(children, key=keyf, reverse=self.sort_desc)

    def _insert(self, parent_iid, n, label=None):
        self.iid_seq += 1
        iid = f"n{self.iid_seq}"
        n.iid = iid
        self.items[iid] = n
        tags = ("error",) if n.error else (("dir",) if n.is_dir else ())
        text = " " + disp(label if label is not None else n.name)
        if n.error:
            text += f"   [{n.error}]"
        self.tree.insert(parent_iid, "end", iid=iid, text=text, image=self._icon(n),
                         values=self._values(n), tags=tags)
        if n.is_dir and n.children:
            self.tree.insert(iid, "end", iid=iid + "::ph", text="")
        return iid

    def _populate(self, n):
        if not n.iid:
            return
        ph = n.iid + "::ph"
        if not self.tree.exists(ph):
            return
        self.tree.delete(ph)
        kids = self._sorted(n.children)
        limit = max(50, int(self.cfg.get("max_children", 500)))
        for c in kids[:limit]:
            self._insert(n.iid, c)
        rest = kids[limit:]
        if rest:
            rs = sum(self._sz(c) for c in rest)
            ps = self._sz(n)
            p = rs / ps if ps else 0
            self.tree.insert(n.iid, "end", iid=n.iid + "::more", tags=("other",),
                             text="   " + _("… mais {n} itens menores").format(n=fmt_int(len(rest))),
                             values=(fmt_size(rs, self.unit_var.get()), f"{pct_bar(p)} {_num(p * 100, 1)}%",
                                     "", "", ""))

    def _open(self, n):
        if n.iid:
            self._populate(n)
            self.tree.item(n.iid, open=True)

    def _forget(self, n):
        stack = [n]
        while stack:
            x = stack.pop()
            if x.iid is None:
                continue
            self.items.pop(x.iid, None)
            x.iid = None
            if x.children:
                stack.extend(x.children)

    def _rebuild(self, keep_open=True):
        open_nodes, sel = [], []
        if keep_open:
            for iid, n in self.items.items():
                if n.is_dir and self.tree.exists(iid) and self.tree.item(iid, "open"):
                    open_nodes.append(n)
            sel = [self.items[i] for i in self.tree.selection() if i in self.items]
        for n in self.items.values():
            n.iid = None
        self.items = {}
        self.tree.delete(*self.tree.get_children(""))
        if not self.view_root:
            return
        self._insert("", self.view_root, label=self.view_root.path)
        self._open(self.view_root)
        for n in sorted(open_nodes, key=lambda x: x.depth()):
            self._open(n)
        sel = [n.iid for n in sel if n.iid]
        if sel:
            self.tree.selection_set(sel)
            self.tree.see(sel[0])
        else:
            self.tree.selection_set(self.view_root.iid)
            self.tree.focus(self.view_root.iid)

    def _refresh_all_values(self):
        for iid, n in self.items.items():
            if self.tree.exists(iid):
                self.tree.item(iid, values=self._values(n))

    def _update_header(self):
        n = self.view_root
        if not n:
            self.header.configure(text=_("Nenhuma pasta escaneada"))
            self.subheader.configure(text="")
            self._draw_disk()
            return
        self.header.configure(text=disp(n.path))
        modo = _("espaço em disco") if self.mode_var.get() == "alloc" else _("tamanho dos arquivos")
        parts = [_("Total: {size}").format(size=fmt_size(self._sz(n), self.unit_var.get())),
                 _("{n} arquivos").format(n=fmt_int(n.files)), _("{n} pastas").format(n=fmt_int(n.dirs)),
                 _("modo: {m}").format(m=modo)]
        self.subheader.configure(text="   •   ".join(parts))
        self._draw_disk()

    def _mark_dirty(self):
        self.top_dirty = self.types_dirty = True
        self._update_header()
        self._refresh_active_tab()
        self._draw_chart()

    # ---------------- ordenação / unidades ----------------
    def _update_headings(self):
        names = {"#0": _("Nome"), "size": _("Tamanho"), "pct": _("% da pasta pai"), "files": _("Arquivos"),
                 "dirs": _("Pastas"), "mtime": _("Modificado")}
        arrow = "▾" if self.sort_desc else "▴"
        active = "#0" if self.sort_key == "name" else self.sort_key
        for col, txt in names.items():
            self.tree.heading(col, text=f"{txt} {arrow}" if col == active else txt)

    def sort_by(self, key):
        if self.sort_key == key or (key == "pct" and self.sort_key == "size"):
            self.sort_desc = not self.sort_desc
        else:
            self.sort_desc = key != "name"
        self.sort_key = "size" if key == "pct" else key
        self._update_headings()
        self._rebuild(keep_open=True)

    def on_unit_change(self):
        self.cfg["unit"] = self.unit_var.get()
        self._rebuild(keep_open=True)
        self._mark_dirty()

    def on_mode_change(self):
        self.cfg["size_mode"] = self.mode_var.get()
        self._rebuild(keep_open=True)
        self._mark_dirty()

    # ---------------- eventos ----------------
    def _on_open(self, event):
        n = self.items.get(self.tree.focus())
        if n:
            self._populate(n)

    def _on_select(self, event=None):
        nodes = self._selected_nodes()
        if nodes and not self.busy:
            n = nodes[0]
            extra = ""
            if len(nodes) > 1:
                extra = "   " + _("(+{n} selecionados, total {size})").format(
                    n=len(nodes) - 1, size=fmt_size(sum(self._sz(x) for x in nodes)))
            self.status.configure(text=f"{disp(n.path)}  —  {fmt_size(self._sz(n), self.unit_var.get())}{extra}")
        self._draw_chart()

    def _on_right_click(self, event):
        tv = event.widget
        row = tv.identify_row(event.y)
        if row and row not in tv.selection():
            tv.selection_set(row)
            tv.focus(row)
        if self._selected_nodes():
            self.ctx.tk_popup(event.x_root, event.y_root)

    def _active_tree(self):
        try:
            idx = self.nb.index(self.nb.select())
        except tk.TclError:
            return None
        return {0: self.tree, 1: self.top_tree}.get(idx)

    def _selected_nodes(self):
        tv = self._active_tree()
        if tv is self.tree:
            return [self.items[i] for i in tv.selection() if i in self.items]
        if tv is self.top_tree:
            return [self.top_items[i] for i in tv.selection() if i in self.top_items]
        return []

    @staticmethod
    def _dedupe(nodes):
        """Remove nós cujo ancestral também está na lista."""
        ids = {id(n) for n in nodes}
        out, seen = [], set()
        for n in nodes:
            if id(n) in seen:
                continue
            seen.add(id(n))
            a = n.parent
            while a is not None and id(a) not in ids:
                a = a.parent
            if a is None:
                out.append(n)
        return out

    # ---------------- varredura ----------------
    def _opts(self):
        return {"same_fs": bool(self.cfg.get("same_fs")), "excludes": list(self.cfg.get("excludes", []))}

    def _set_busy(self, kind, text):
        self.busy = kind
        self.status.configure(text=text)
        for b in (self.btn_scan, self.btn_up, self.btn_rescan):
            b.state(["disabled"])
        self.progress.pack(side="right", padx=(8, 0))
        self.progress.start(12)
        if kind == "scan":
            self.btn_stop.pack(side="right", padx=(8, 0))
        self.root.configure(cursor="watch")

    def _clear_busy(self):
        self.busy = None
        self.progress.stop()
        self.progress.pack_forget()
        self.btn_stop.pack_forget()
        for b in (self.btn_scan, self.btn_up, self.btn_rescan):
            b.state(["!disabled"])
        self.root.configure(cursor="")

    def choose_folder(self):
        d = filedialog.askdirectory(initialdir=self.path_var.get() or os.path.expanduser("~"),
                                    title=_("Escolha a pasta para analisar"), mustexist=True)
        if d:
            self.path_var.set(d)
            self.start_scan()

    def start_scan(self, path=None):
        if self.busy:
            return
        path = os.path.abspath(os.path.expanduser((path or self.path_var.get()).strip() or "~"))
        if not os.path.isdir(path):
            messagebox.showerror(APP_NAME, _("Pasta não encontrada:\n{p}").format(p=path), parent=self.root)
            return
        self.path_var.set(path)
        self.cfg["last_path"] = path
        self.cancel.clear()
        self._set_busy("scan", _("Escaneando {p} …").format(p=path))
        opts, t0 = self._opts(), time.monotonic()

        def work():
            try:
                rt, count = scan_tree(path, opts, self.cancel, lambda c, p: self.q.put(("progress", c, p)))
                self.q.put(("scan_done", rt, count, time.monotonic() - t0))
            except Cancelled:
                self.q.put(("cancelled",))
            except Exception as e:  # noqa: BLE001
                self.q.put(("error", _("Falha ao escanear:\n{e}").format(e=e)))

        threading.Thread(target=work, daemon=True).start()

    def stop(self):
        if self.busy == "scan":
            self.cancel.set()

    def rescan_all(self):
        if self.scan_root:
            self._start_rescan([self.scan_root])
        else:
            self.start_scan()

    def rescan_selected(self):
        nodes = [n for n in self._selected_nodes() if n.is_dir]
        if not nodes and self.view_root:
            nodes = [self.view_root]
        if nodes:
            self._start_rescan(nodes)

    def _start_rescan(self, nodes):
        if self.busy or not nodes:
            return
        jobs = [(n, n.path) for n in self._dedupe(nodes)]
        self.cancel.clear()
        self._set_busy("scan", _("Reescaneando …"))
        opts, t0 = self._opts(), time.monotonic()

        def work():
            out, total = [], 0
            try:
                for n, p in jobs:
                    try:
                        new, c = scan_tree(p, opts, self.cancel, lambda c, pp: self.q.put(("progress", c, pp)))
                        total += c
                        out.append((n, new))
                    except OSError:
                        out.append((n, None))
                self.q.put(("rescan_done", out, total, time.monotonic() - t0))
            except Cancelled:
                self.q.put(("cancelled",))

        threading.Thread(target=work, daemon=True).start()

    def _apply_rescan(self, node, new):
        if new is None:
            if not os.path.lexists(node.path) and node.parent is not None:
                self._remove_node(node)
            return
        ds, da = new.size - node.size, new.alloc - node.alloc
        df, dd = new.files - node.files, new.dirs - node.dirs
        was_open = bool(node.iid and self.tree.exists(node.iid) and self.tree.item(node.iid, "open"))
        if node.iid and self.tree.exists(node.iid):
            for c in node.children:
                self._forget(c)
            kids = self.tree.get_children(node.iid)
            if kids:
                self.tree.delete(*kids)
        for c in new.children:
            c.parent = node
        node.children = new.children
        node.size, node.alloc, node.files, node.dirs = new.size, new.alloc, new.files, new.dirs
        node.mtime, node.error = new.mtime, new.error
        a = node.parent
        while a is not None:
            a.size += ds
            a.alloc += da
            a.files += df
            a.dirs += dd
            a = a.parent
        if node.iid and self.tree.exists(node.iid):
            self.tree.item(node.iid, image=self._icon(node))
            if node.children:
                self.tree.insert(node.iid, "end", iid=node.iid + "::ph", text="")
            if was_open:
                self._open(node)

    def _poll(self):
        try:
            while True:
                self._handle(self.q.get_nowait())
        except queue.Empty:
            pass
        self.root.after(80, self._poll)

    def _handle(self, msg):
        kind = msg[0]
        if kind == "progress":
            _k, c, p = msg
            p = disp(p)
            if len(p) > 90:
                p = "…" + p[-89:]
            self.status.configure(text=_("Escaneando… {n} itens   {p}").format(n=fmt_int(c), p=p))
        elif kind == "scan_done":
            _k, rt, count, secs = msg
            self._clear_busy()
            self.scan_root = self.view_root = rt
            self._rebuild(keep_open=False)
            self._mark_dirty()
            self.status.configure(text=_("Concluído: {n} itens em {s} s.").format(n=fmt_int(count), s=_num(secs, 1)))
        elif kind == "rescan_done":
            _k, out, count, secs = msg
            self._clear_busy()
            for n, new in out:
                self._apply_rescan(n, new)
            self._refresh_all_values()
            self._mark_dirty()
            self.status.configure(text=_("Reescaneado: {n} itens em {s} s.").format(n=fmt_int(count), s=_num(secs, 1)))
        elif kind == "cancelled":
            self._clear_busy()
            self.status.configure(text=_("Varredura cancelada."))
        elif kind == "error":
            self._clear_busy()
            self.status.configure(text=_("Erro."))
            messagebox.showerror(APP_NAME, msg[1], parent=self.root)
        elif kind == "delete_done":
            self._finish_delete(msg[1], msg[2])

    # ---------------- navegação ----------------
    def zoom_in(self):
        nodes = [n for n in self._selected_nodes() if n.is_dir]
        if nodes and nodes[0] is not self.view_root:
            self.view_root = nodes[0]
            self._rebuild(keep_open=False)
            self._mark_dirty()

    def go_up(self):
        if self.busy or not self.view_root:
            return
        if self.view_root.parent is not None:
            prev = self.view_root
            self.view_root = prev.parent
            self._rebuild(keep_open=False)
            self._mark_dirty()
            self.reveal(prev)
        else:
            parent = os.path.dirname(self.view_root.path.rstrip("/")) or "/"
            if parent != self.view_root.path and messagebox.askyesno(
                    APP_NAME, _("A pasta pai não foi escaneada.\nEscanear {p}?").format(p=parent), parent=self.root):
                self.start_scan(parent)

    def reveal(self, node, _retry=True):
        top = node
        while top.parent is not None:
            top = top.parent
        if top is not self.scan_root:  # nó de uma varredura anterior
            return
        chain, a = [], node.parent
        while a is not None and a is not self.view_root:
            chain.append(a)
            a = a.parent
        if a is None and node is not self.view_root:
            self.view_root = self.scan_root
            self._rebuild(keep_open=False)
            self._mark_dirty()
            return self.reveal(node, False) if _retry and node is not self.scan_root else None
        self._open(self.view_root)
        for anc in reversed(chain):
            self._open(anc)
        if node.iid:
            self.nb.select(0)
            self.tree.selection_set(node.iid)
            self.tree.focus(node.iid)
            self.tree.see(node.iid)
        else:
            self.status.configure(text=_("Item não exibido (fora do limite de itens por pasta)."))

    def reveal_selected_top(self):
        nodes = self._selected_nodes()
        if nodes:
            self.reveal(nodes[0])

    # ---------------- ações ----------------
    def _popen(self, args, cwd=None):
        try:
            subprocess.Popen(args, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        except OSError as e:
            messagebox.showerror(APP_NAME, _("Não foi possível executar {cmd}:\n{e}").format(cmd=args[0], e=e),
                                 parent=self.root)

    def open_url(self, url):
        if url and shutil.which("xdg-open"):
            self._popen(["xdg-open", url])

    def open_selected(self):
        for n in self._selected_nodes()[:5]:
            if shutil.which("xdg-open"):
                self._popen(["xdg-open", n.path])

    def reveal_in_fm(self):
        nodes = self._selected_nodes()
        if not nodes:
            return
        n = nodes[0]
        target = n.path if n.is_dir else os.path.dirname(n.path)
        # Tenta selecionar o arquivo via D-Bus (Nautilus, Dolphin, Nemo…); senão abre a pasta.
        if not n.is_dir and shutil.which("dbus-send"):
            uri = "file://" + quote(n.path.encode("utf-8", "surrogateescape"))
            r = subprocess.run(["dbus-send", "--session", "--dest=org.freedesktop.FileManager1",
                                "--type=method_call", "/org/freedesktop/FileManager1",
                                "org.freedesktop.FileManager1.ShowItems", f"array:string:{uri}", "string:"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if r.returncode == 0:
                return
        self._popen(["xdg-open", target])

    def open_terminal(self):
        nodes = self._selected_nodes()
        if not nodes:
            return
        n = nodes[0]
        cwd = n.path if n.is_dir else os.path.dirname(n.path)
        for term in ("x-terminal-emulator", "gnome-terminal", "konsole", "xfce4-terminal", "kgx", "tilix",
                     "kitty", "alacritty", "wezterm", "mate-terminal", "lxterminal", "xterm"):
            if shutil.which(term):
                self._popen([term], cwd=cwd)
                return
        messagebox.showwarning(APP_NAME, _("Nenhum emulador de terminal encontrado."), parent=self.root)

    def _to_clipboard(self, lines, msg):
        if not lines:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append("\n".join(lines))
        self.root.update()  # entrega o texto ao gerenciador de área de transferência
        self.status.configure(text=msg.format(n=len(lines)))

    def copy_path(self):
        self._to_clipboard([disp(n.path) for n in self._selected_nodes()], _("{n} caminho(s) copiado(s)."))

    def copy_name(self):
        names = []
        for n in self._selected_nodes():
            names.append(disp(os.path.basename(n.path.rstrip("/")) or "/"))
        self._to_clipboard(names, _("{n} nome(s) copiado(s)."))

    def copy_parent_dir(self):
        dirs = []
        for n in self._selected_nodes():
            d = disp(os.path.dirname(n.path.rstrip("/")) or "/")
            if d not in dirs:
                dirs.append(d)
        self._to_clipboard(dirs, _("{n} diretório(s) copiado(s)."))

    @staticmethod
    def _node_changed(n):
        """O item mudou no disco desde a varredura (sumiu, virou link, trocou de tipo)?"""
        try:
            st = os.lstat(n.path)
            return (stat.S_ISDIR(st.st_mode) != n.is_dir) or (stat.S_ISLNK(st.st_mode) != n.is_link)
        except OSError:
            return True

    def rename_selected(self):
        if self.busy:
            return
        nodes = self._selected_nodes()
        if len(nodes) != 1:
            if nodes:
                messagebox.showinfo(APP_NAME, _("Selecione um único item para renomear."), parent=self.root)
            return
        n = nodes[0]
        if n.parent is None:
            messagebox.showwarning(APP_NAME, _("Não dá para renomear a pasta raiz da varredura.\n"
                                               "Renomeie-a pelo gerenciador de arquivos e escaneie de novo."),
                                   parent=self.root)
            return
        reason = rename_block_reason(n.path)
        if reason:
            messagebox.showerror(APP_NAME, _("Renomeação bloqueada — {reason}:\n{p}").format(
                reason=reason, p=disp(n.path)), parent=self.root)
            return
        if self._node_changed(n):
            messagebox.showwarning(APP_NAME, _("O item mudou desde a varredura. Reescaneie (F5) antes:\n{p}")
                                   .format(p=disp(n.path)), parent=self.root)
            return

        old_name = disp(n.name)
        win, fr = self._dialog(_("Renomear — {name}").format(name=old_name))
        ttk.Label(fr, text=_("Novo nome:")).pack(anchor="w")
        var = tk.StringVar(value=old_name)
        ent = ttk.Entry(fr, textvariable=var, width=52)
        ent.pack(fill="x", pady=(4, 2), ipady=3)
        err = tk.StringVar()
        ttk.Label(fr, textvariable=err, foreground=self._t()["error"], wraplength=420).pack(anchor="w", pady=(2, 0))

        def fail(msg):
            err.set(msg)
            ent.focus_set()

        def ok(_e=None):
            new = var.get()
            if new == old_name or new == n.name:
                win.destroy()
                return
            if not new.strip():
                return fail(_("O nome não pode ficar vazio."))
            if "/" in new or "\0" in new:
                return fail(_("O nome não pode conter “/”."))
            if new in (".", ".."):
                return fail(_("Nome inválido."))
            if len(new.encode("utf-8", "surrogateescape")) > 255:
                return fail(_("Nome muito longo (máximo 255 bytes)."))
            if self._node_changed(n):
                return fail(_("O item mudou desde a varredura. Reescaneie (F5) antes:\n{p}").format(p=old_name))
            old_path = n.path
            dest = os.path.join(os.path.dirname(old_path), new)
            if os.path.lexists(dest):
                return fail(_("Já existe um item com esse nome nesta pasta."))
            try:
                os.rename(old_path, dest)
            except OSError as e:
                return fail(_("Não foi possível renomear: {err}").format(err=e.strerror or str(e)))
            n.name = new
            win.destroy()
            self._rebuild(keep_open=True)
            self._mark_dirty()
            self.status.configure(text=_("Renomeado: {old} → {new}").format(old=old_name, new=disp(new)))

        ent.bind("<Return>", ok)
        btns = ttk.Frame(fr)
        btns.pack(fill="x", pady=(12, 0))
        ttk.Button(btns, text=_("Renomear"), style="Accent.TButton", command=ok).pack(side="right")
        ttk.Button(btns, text=_("Cancelar"), command=win.destroy).pack(side="right", padx=6)
        ent.focus_set()
        stem_end = len(old_name)
        if not n.is_dir and "." in old_name.lstrip("."):
            stem_end = old_name.rfind(".")
        ent.selection_range(0, stem_end)
        ent.icursor(stem_end)

    def delete_selected(self, permanent=False):
        if self.busy:
            return
        nodes = self._dedupe(self._selected_nodes())
        if not nodes:
            return
        for n in nodes:
            if n is self.view_root or n.parent is None:
                messagebox.showwarning(APP_NAME, _("Não dá para excluir a pasta exibida no topo.\n"
                                                   "Use ▲ Subir e selecione-a a partir da pasta pai."),
                                       parent=self.root)
                return
        mounts = mount_points()
        for n in nodes:
            reason = delete_block_reason(n.path, mounts)
            if reason:
                messagebox.showerror(APP_NAME, _("Exclusão bloqueada — {r}:\n{p}").format(r=reason, p=disp(n.path)),
                                     parent=self.root)
                return
            # O item mudou desde a varredura? (sumiu, virou link, trocou de tipo)
            try:
                st = os.lstat(n.path)
                changed = (stat.S_ISDIR(st.st_mode) != n.is_dir) or (stat.S_ISLNK(st.st_mode) != n.is_link)
            except OSError:
                changed = True
            if changed:
                messagebox.showwarning(APP_NAME, _("O item mudou desde a varredura. Reescaneie (F5) antes:\n{p}")
                                       .format(p=disp(n.path)), parent=self.root)
                return
        total = sum(self._sz(n) for n in nodes)
        lst = "\n".join("• " + disp(n.path) for n in nodes[:8])
        if len(nodes) > 8:
            lst += "\n" + _("… e mais {n}").format(n=len(nodes) - 8)
        if permanent:
            ok = messagebox.askyesno(
                _("Excluir permanentemente"),
                _("EXCLUIR PERMANENTEMENTE {n} item(ns) ({size})?\n\n{lst}\n\nEsta ação NÃO pode ser desfeita.")
                .format(n=len(nodes), size=fmt_size(total), lst=lst),
                icon="warning", default="no", parent=self.root)
        else:
            ok = messagebox.askyesno(
                _("Mover para a Lixeira"),
                _("Mover {n} item(ns) ({size}) para a Lixeira?\n\n{lst}").format(n=len(nodes), size=fmt_size(total),
                                                                                  lst=lst),
                default="no", parent=self.root)
        if not ok:
            return
        jobs = [(n, n.path) for n in nodes]
        self._set_busy("delete", _("Excluindo…") if permanent else _("Movendo para a Lixeira…"))

        def work():
            results = []
            for n, p in jobs:
                try:
                    (remove_path if permanent else move_to_trash)(p)
                    results.append((n, None))
                except Exception as e:  # noqa: BLE001
                    results.append((n, str(e)))
            self.q.put(("delete_done", results, permanent))

        threading.Thread(target=work, daemon=True).start()

    def _remove_node(self, n):
        p = n.parent
        if p is None:
            return
        try:
            p.children.remove(n)
        except ValueError:
            return
        ds, da = n.size, n.alloc
        df, dd = n.files, (n.dirs + 1 if n.is_dir else 0)
        a = p
        while a is not None:
            a.size -= ds
            a.alloc -= da
            a.files -= df
            a.dirs -= dd
            a = a.parent
        iid = n.iid
        self._forget(n)
        if iid and self.tree.exists(iid):
            self.tree.delete(iid)

    def _finish_delete(self, results, permanent):
        self._clear_busy()
        freed, ok, failed, to_rescan = 0, 0, [], []
        for n, err in results:
            if err is None or not os.path.lexists(n.path):
                freed += self._sz(n)
                ok += 1
                self._remove_node(n)
            else:
                failed.append(f"• {disp(n.path)}\n   {err}")
                if n.is_dir:
                    to_rescan.append(n)
        self._refresh_all_values()
        self._mark_dirty()
        msg = (_("{n} item(ns) excluído(s) — {size} liberados.") if permanent
               else _("{n} item(ns) enviado(s) para a Lixeira — {size} liberados."))
        self.status.configure(text=msg.format(n=ok, size=fmt_size(freed)))
        if failed:
            messagebox.showerror(APP_NAME, _("Alguns itens falharam:") + "\n\n" + "\n".join(failed[:10]) +
                                 ("\n…" if len(failed) > 10 else "") + "\n\n" +
                                 _("Dica: itens de outro usuário/root exigem permissão."), parent=self.root)
        if to_rescan:
            self._start_rescan(to_rescan)

    def _dialog(self, title):
        t = self._t()
        win = tk.Toplevel(self.root)
        win.title(title)
        win.configure(bg=t["bg"])
        win.transient(self.root)
        win.bind("<Escape>", lambda e: win.destroy())
        fr = ttk.Frame(win, padding=18)
        fr.pack(fill="both", expand=True)
        return win, fr

    def show_properties(self):
        nodes = self._selected_nodes()
        if not nodes:
            return
        n = nodes[0]
        rows = [(_("Caminho"), disp(n.path)),
                (_("Tipo"), _("Pasta") if n.is_dir else (_("Link simbólico") if n.is_link else _("Arquivo"))),
                (_("Tamanho dos arquivos"), f"{fmt_size(n.size)}  ({fmt_int(n.size)} bytes)"),
                (_("Espaço em disco"), f"{fmt_size(n.alloc)}  ({fmt_int(n.alloc)} bytes)")]
        if n.is_dir:
            rows += [(_("Arquivos"), fmt_int(n.files)), (_("Subpastas"), fmt_int(n.dirs))]
        try:
            st = os.lstat(n.path)
            try:
                owner = pwd.getpwuid(st.st_uid).pw_name
            except KeyError:
                owner = str(st.st_uid)
            try:
                group = grp.getgrgid(st.st_gid).gr_name
            except KeyError:
                group = str(st.st_gid)
            rows += [(_("Dono / grupo"), f"{owner} / {group}"),
                     (_("Permissões"), f"{stat.filemode(st.st_mode)}  ({oct(st.st_mode & 0o7777)[2:]})"),
                     (_("Modificado"), fmt_time(st.st_mtime)), (_("Acessado"), fmt_time(st.st_atime)),
                     ("Inode", str(st.st_ino))]
            if n.is_link:
                rows.append((_("Aponta para"), disp(os.readlink(n.path))))
        except OSError as e:
            rows.append((_("Erro"), e.strerror or str(e)))
        if n.error:
            rows.append((_("Erro de leitura"), n.error))

        win, fr = self._dialog(_("Propriedades — {name}").format(name=disp(n.name)))
        for r, (k, v) in enumerate(rows):
            ttk.Label(fr, text=k + ":", style="Muted.TLabel").grid(row=r, column=0, sticky="nw", padx=(0, 12), pady=2)
            ttk.Label(fr, text=v, wraplength=520).grid(row=r, column=1, sticky="w", pady=2)
        ttk.Button(fr, text=_("Fechar"), command=win.destroy).grid(row=len(rows), column=1, sticky="e", pady=(12, 0))

    # ---------------- abas extras ----------------
    def _refresh_active_tab(self):
        try:
            idx = self.nb.index(self.nb.select())
        except tk.TclError:
            return
        if idx == 1 and self.top_dirty:
            self.refresh_top()
        elif idx == 2 and self.types_dirty:
            self.refresh_types()

    def refresh_top(self):
        self.top_tree.delete(*self.top_tree.get_children(""))
        self.top_items = {}
        self.top_dirty = False
        if not self.view_root:
            return
        flt = self.top_filter.get().strip().lower()
        try:
            count = max(1, min(100000, int(self.top_count.get())))
        except ValueError:
            count = 200
        self.cfg["top_count"] = count
        files = (x for x in iter_nodes(self.view_root)
                 if not x.is_dir and (not flt or flt in disp(x.name).lower()))
        best = heapq.nlargest(count, files, key=self._sz)
        total = self._sz(self.view_root) or 1
        unit = self.unit_var.get()
        for i, x in enumerate(best):
            iid = f"t{i}"
            self.top_items[iid] = x
            p = self._sz(x) / total
            self.top_tree.insert("", "end", iid=iid, text=" " + disp(x.name), image=self._icon(x),
                                 values=(fmt_size(self._sz(x), unit), f"{pct_bar(p)} {_num(p * 100, 2)}%",
                                         fmt_time(x.mtime), disp(x.parent.path)))

    def refresh_types(self):
        self.types_tree.delete(*self.types_tree.get_children(""))
        self.types_dirty = False
        if not self.view_root:
            return
        alloc = self.mode_var.get() == "alloc"
        agg = {}
        for x in iter_nodes(self.view_root):
            if not x.is_dir:
                ext = os.path.splitext(x.name)[1].lower() or _("(sem extensão)")
                a = agg.get(ext)
                if a is None:
                    a = agg[ext] = [0, 0]
                a[0] += x.alloc if alloc else x.size
                a[1] += 1
        total = self._sz(self.view_root) or 1
        unit = self.unit_var.get()
        for ext, (sz, cnt) in sorted(agg.items(), key=lambda kv: kv[1][0], reverse=True)[:1000]:
            p = sz / total
            self.types_tree.insert("", "end", values=(disp(ext), fmt_size(sz, unit),
                                                      f"{pct_bar(p)} {_num(p * 100, 2)}%", fmt_int(cnt)))

    # ---------------- desenho com efeitos ----------------
    def _forget_pulse(self, canvas):
        self._pulse = [p for p in self._pulse if p[0] is not canvas]

    def _glow_rect(self, c, x1, y1, x2, y2, color, tags=(), layers=((6, 0.86), (4, 0.72), (2, 0.5)), bg=None):
        """Retângulo com halo (camadas da cor misturadas com o fundo). No Midnight, o halo pulsa."""
        t = self._t()
        bg = bg or t["panel"]
        for spread, fade in layers:
            it = c.create_rectangle(x1 - spread, y1 - spread, x2 + spread, y2 + spread,
                                    fill=blend(color, bg, fade), outline="", tags=tags)
            if t["fx"] == "blood":
                self._pulse.append((c, it, color, bg, fade, 0.97))
        return c.create_rectangle(x1, y1, x2, y2, fill=color, outline="", tags=tags)

    def _glow_text(self, c, x, y, text, color, font, anchor="nw", tags=()):
        """Texto com brilho: cópias deslocadas em tom escurecido atrás do texto."""
        t = self._t()
        bg = t["panel"]
        halo = blend(color, bg, 0.65)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-2, 0), (2, 0)):
            it = c.create_text(x + dx, y + dy, anchor=anchor, text=text, fill=halo, font=font, tags=tags)
            if t["fx"] == "blood":
                self._pulse.append((c, it, color, bg, 0.55, 0.97))
        it = c.create_text(x, y, anchor=anchor, text=text, fill=color, font=font, tags=tags)
        if t["fx"] == "blood":
            self._pulse.append((c, it, color, bg, 0.0, 0.3))
        return it

    def _chart_node(self):
        if self._active_tree() is self.tree:
            nodes = self._selected_nodes()
            if nodes:
                n = nodes[0]
                return n if n.is_dir else n.parent
        return self.view_root

    def _draw_chart(self):
        c = self.chart
        c.delete("all")
        self._forget_pulse(c)
        self._drips = []
        t = self._t()
        fx, mono = t["fx"], t["mono"]
        glow = fx in ("neon", "blood")
        palette = t["chart"]
        W, H = max(c.winfo_width(), 200), max(c.winfo_height(), 200)
        if t["grid"]:  # grade de fundo estilo synthwave
            for gx in range(0, W, 28):
                c.create_line(gx, 0, gx, H, fill=t["grid"], tags="grid")
            for gy in range(0, H, 28):
                c.create_line(0, gy, W, gy, fill=t["grid"], tags="grid")
        bold = self.font_mono_bold if mono else self.font_bold
        header = self.font_mono_header if mono else self.font_header
        n = self._chart_node()
        if n is None:
            msg = _("Escolha uma pasta e clique em Escanear")
            if glow:
                self._glow_text(c, W / 2, H / 2, msg, t["title"], bold, anchor="center", tags="title")
            else:
                c.create_text(W / 2, H / 2, text=msg, fill=t["muted"], font=bold)
            return
        pad = 18
        bw = W - 2 * pad
        total = self._sz(n)
        unit = self.unit_var.get()
        cw = 9 if mono else 7.5
        maxc = max(10, int(bw / cw))
        name = disp(n.name if n is not self.view_root else n.path)
        if len(name) > maxc:
            name = "…" + name[-(maxc - 1):]
        sep = " // " if mono else "  •  "
        info = sep.join([fmt_size(total, unit), _("{n} arquivos").format(n=fmt_int(n.files)),
                         _("{n} pastas").format(n=fmt_int(n.dirs))])
        if glow:
            self._glow_text(c, pad, pad, name, t["title"], header, tags="title")
        else:
            c.create_text(pad, pad, anchor="nw", text=name, fill=t["title"], font=header)
        c.create_text(pad, pad + 30, anchor="nw", fill=t["subtitle"], font=bold if mono else None, text=info)
        y = pad + 62
        kids = sorted(n.children or [], key=self._sz, reverse=True)
        if not kids or total <= 0:
            c.create_text(pad, y, anchor="nw", text=_("Pasta vazia."), fill=t["muted"])
            return
        txt_font = bold if mono else tkfont.nametofont("TkDefaultFont")
        # Painel estreito: se nome + tamanho não cabem na mesma linha, o tamanho e a % descem
        # para uma segunda linha, acima da barra (layout "empilhado").
        stacked = False
        for k in kids[:12]:
            lab = disp(k.name) + ("/" if k.is_dir else "")
            val = f"{fmt_size(self._sz(k), unit)}  {_num(self._sz(k) / total * 100, 1)}%"
            if txt_font.measure(lab) + txt_font.measure(val) + 18 + 12 > bw:
                stacked = True
                break
        row_h = 60 if stacked else 40
        rows_fit = max(1, int((H - y - row_h - pad) // row_h))
        top = kids[:min(12, rows_fit)]
        rest = kids[len(top):]
        rest_sz = sum(self._sz(k) for k in rest)

        # barra empilhada
        if glow:
            self._glow_rect(c, pad, y, pad + bw, y + 20, t["accent"], layers=((5, 0.9), (3, 0.8), (1, 0.6)))
        c.create_rectangle(pad, y, pad + bw, y + 20, fill=t["track"], outline="")
        x = pad
        for i, k in enumerate(top):
            w = bw * self._sz(k) / total
            if w >= 1:
                c.create_rectangle(x, y, x + w, y + 20, fill=palette[i % len(palette)], outline=t["panel"])
            x += w
        y += 38

        entries = [(k, palette[i % len(palette)]) for i, k in enumerate(top)]
        if rest:
            entries.append((None, t["muted"]))
        for i, (k, color) in enumerate(entries):
            if k is None:
                label = _("Outros ({n} item)" if len(rest) == 1 else "Outros ({n} itens)").format(n=fmt_int(len(rest)))
                sz = rest_sz
            else:
                label, sz = disp(k.name) + ("/" if k.is_dir else ""), self._sz(k)
            p = sz / total
            lab_max = max(8, int((bw - 18 if stacked else bw * 0.62) / cw))
            if len(label) > lab_max:
                label = label[:lab_max - 1] + "…"
            tag = f"row{i}"
            c.create_rectangle(pad - 6, y - 4, pad + bw + 6, y + (53 if stacked else 34), fill=t["panel"],
                               outline="", tags=(tag, f"{tag}bg"))
            txt_font = bold if mono else None
            val_txt = f"{fmt_size(sz, unit)}  {_num(p * 100, 1)}%"
            by = y + 38 if stacked else y + 20      # topo da barrinha de proporção
            if glow:
                self._glow_rect(c, pad, y + 3, pad + 10, y + 13, color, tags=tag, layers=((3, 0.8), (1, 0.55)))
            else:
                c.create_rectangle(pad, y + 3, pad + 10, y + 13, fill=color, outline="", tags=tag)
            c.create_text(pad + 18, y + 8, anchor="w", text=label, fill=t["fg"], tags=tag, font=txt_font)
            if stacked:
                c.create_text(pad + 18, y + 22, anchor="w", fill=color if glow else t["muted"], tags=tag,
                              font=txt_font, text=val_txt)
            else:
                c.create_text(pad + bw, y + 8, anchor="e", fill=color if glow else t["muted"], tags=tag,
                              font=txt_font, text=val_txt)
            c.create_rectangle(pad, by, pad + bw, by + 6, fill=t["track"], outline="", tags=tag)
            if glow:
                self._glow_rect(c, pad, by, pad + max(2, bw * p), by + 6, color, tags=tag)
            else:
                c.create_rectangle(pad, by, pad + max(2, bw * p), by + 6, fill=color, outline="", tags=tag)
            if k is not None:
                c.tag_bind(tag, "<Button-1>", lambda e, node=k: self.reveal(node))
                c.tag_bind(tag, "<Double-1>", lambda e, node=k: self._chart_zoom(node))
                c.tag_bind(tag, "<Enter>", lambda e, tg=tag: (c.itemconfigure(f"{tg}bg", fill=t["hover"]),
                                                               c.configure(cursor="hand2")))
                c.tag_bind(tag, "<Leave>", lambda e, tg=tag: (c.itemconfigure(f"{tg}bg", fill=t["panel"]),
                                                               c.configure(cursor="")))
            y += row_h
        c.create_text(pad, H - pad, anchor="sw", fill=t["muted"], width=bw, font=bold if mono else None,
                      text=_("Clique: localizar  •  Duplo clique: entrar na pasta"))

    def _draw_disk(self):
        """Barra de uso do disco no rodapé (total, usado, livre), com as cores do tema."""
        c = getattr(self, "disk_canvas", None)
        if c is None or not c.winfo_exists():
            return
        c.delete("all")
        self._forget_pulse(c)
        t = self._t()
        mono = t["mono"]
        font = self.font_mono_bold if mono else self.font_bold
        small = self.font_mono_bold if mono else tkfont.nametofont("TkDefaultFont")
        W, H = max(c.winfo_width(), 400), int(c.cget("height"))
        cy = H / 2
        if self.view_root:
            path = self.view_root.path
        else:
            path = os.path.expanduser(self.path_var.get().strip() or "~")
            if not os.path.isdir(path):
                path = os.path.expanduser("~")
        try:
            du = shutil.disk_usage(path)
        except OSError:
            c.create_text(0, cy, anchor="w", text=_("Disco: informação indisponível"), fill=t["muted"], font=small)
            return
        if du.total <= 0:
            return
        used_p = du.used / du.total
        used_color = t["disk_warn"] if used_p >= 0.9 else t["disk_used"]

        label = _("Disco {mp}").format(mp=disp(mount_of(path)))
        c.create_text(0, cy, anchor="w", text=label, fill=t["fg"], font=font)
        x0 = font.measure(label) + 14

        # legenda à direita: ■ Usado X (p%)   ■ Livre Y   Total Z
        parts = [(used_color, _("Usado {size} ({p}%)").format(size=fmt_size(du.used), p=_num(used_p * 100, 0))),
                 (t["disk_free"], _("Livre {size}").format(size=fmt_size(du.free))),
                 (None, _("Total {size}").format(size=fmt_size(du.total)))]
        legend_w = sum(small.measure(txt) + (18 if col else 0) + 18 for col, txt in parts)
        x1 = max(x0 + 120, W - legend_w - 8)
        bh = 12
        # trilho (livre) + parte usada
        c.create_rectangle(x0, cy - bh / 2, x1, cy + bh / 2, fill=t["disk_free"], outline=t["border"])
        ux = x0 + (x1 - x0) * used_p
        if t["fx"] in ("neon", "blood"):
            self._glow_rect(c, x0, cy - bh / 2, max(x0 + 2, ux), cy + bh / 2, used_color,
                            layers=((4, 0.85), (2, 0.65)), bg=t["bg"])
        else:
            c.create_rectangle(x0, cy - bh / 2, max(x0 + 2, ux), cy + bh / 2, fill=used_color, outline="")
        # marcas de 25/50/75%
        for q in (0.25, 0.5, 0.75):
            qx = x0 + (x1 - x0) * q
            c.create_line(qx, cy - bh / 2, qx, cy + bh / 2, fill=t["bg"])
        x = x1 + 16
        for col, txt in parts:
            if col:
                c.create_rectangle(x, cy - 5, x + 10, cy + 5, fill=col, outline=t["border"])
                x += 16
            c.create_text(x, cy, anchor="w", text=txt, fill=t["fg"] if col else t["muted"], font=small)
            x += small.measure(txt) + 18

    def _chart_zoom(self, node):
        if node.is_dir:
            self.view_root = node
            self._rebuild(keep_open=False)
            self._mark_dirty()

    # ---------------- efeitos animados (Cyber e Midnight) ----------------
    def _stop_fx(self):
        if self._fx_job is not None:
            try:
                self.root.after_cancel(self._fx_job)
            except tk.TclError:
                pass
            self._fx_job = None
        try:
            self.chart.delete("scan", "drip")
        except (tk.TclError, AttributeError):
            pass
        self._drips = []

    def _start_fx(self):
        if self._fx_job is None and self._t()["fx"] and self.cfg.get("fx_anim", True):
            self._fx_job = self.root.after(40, self._fx_tick)

    def _fx_tick(self):
        self._fx_job = None
        t = self._t()
        if not t["fx"] or not self.cfg.get("fx_anim", True):
            self._stop_fx()
            return
        try:
            if t["fx"] == "neon":
                self._tick_neon(t)
            elif t["fx"] == "blood":
                self._tick_blood(t)
        except tk.TclError:
            pass
        self._fx_job = self.root.after(40, self._fx_tick)

    def _tick_neon(self, t):
        c = self.chart
        W, H = max(c.winfo_width(), 1), max(c.winfo_height(), 1)
        # Linha de varredura (scanline) descendo pelo painel, com rastro
        self._scan_y = (self._scan_y + 3) % (H + 40)
        y = self._scan_y - 20
        if not c.find_withtag("scan"):
            for i, fade in enumerate((0.92, 0.85, 0.75, 0.0)):
                c.create_line(0, 0, W, 0, fill=blend(t["accent"], t["panel"], fade),
                              width=1, tags=("scan", f"scan{i}"), state="disabled")
        for i in range(4):
            c.coords(f"scan{i}", 0, y - (3 - i) * 2, W, y - (3 - i) * 2)
        c.tag_raise("scan")
        # Tremulação de letreiro neon no título (rara e curta)
        if random.random() < 0.025:
            c.itemconfigure("title", fill=blend(t["title"], t["panel"], 0.7))
            self.root.after(random.choice((50, 80, 120)), self._neon_restore)

    def _neon_restore(self):
        t = self._t()
        if t["fx"] != "neon":
            return
        items = self.chart.find_withtag("title")
        if items:
            halo = blend(t["title"], t["panel"], 0.65)
            for it in items[:-1]:
                self.chart.itemconfigure(it, fill=halo)
            self.chart.itemconfigure(items[-1], fill=t["title"])

    def _tick_blood(self, t):
        # 1) brilho pulsando no ritmo de um coração
        intensity = heartbeat(time.monotonic())
        alive = []
        for entry in self._pulse:
            c, it, base, bg, peak, rest = entry
            try:
                c.itemconfigure(it, fill=blend(base, bg, rest - (rest - peak) * intensity))
                alive.append(entry)
            except tk.TclError:
                pass
        self._pulse = alive
        # 2) gotas escorrendo do topo do painel
        c = self.chart
        W, H = max(c.winfo_width(), 40), max(c.winfo_height(), 40)
        if len(self._drips) < 5 and random.random() < 0.03:
            x = random.randint(12, W - 12)
            r = random.uniform(2.5, 4.5)
            trail = c.create_line(x, 0, x, 0, fill=t["drip_trail"], width=max(2, int(r * 1.2)),
                                  capstyle="round", tags="drip", state="disabled")
            drop = c.create_oval(x - r, -r, x + r, r, fill=t["drip"], outline="", tags="drip", state="disabled")
            self._drips.append([x, 0.0, random.uniform(0.1, 0.4), r, trail, drop])
        for d in list(self._drips):
            x, y, v, r, trail, drop = d
            v = min(v + 0.09, 6.0)           # começa lenta (gota se formando) e acelera
            y += v
            d[1], d[2] = y, v
            c.coords(trail, x, max(0.0, y - min(70.0, y * 0.7)), x, y)
            c.coords(drop, x - r, y - r * 1.4, x + r, y + r)
            if y - 70 > H:
                c.delete(trail, drop)
                self._drips.remove(d)
        c.tag_raise("drip")

    # ---------------- diálogos ----------------
    def export_csv(self):
        if not self.view_root:
            return
        fn = filedialog.asksaveasfilename(parent=self.root, defaultextension=".csv",
                                          initialfile="tuxsize_pastas.csv",
                                          filetypes=[("CSV", "*.csv"), (_("Todos"), "*")])
        if not fn:
            return
        try:
            with open(fn, "w", newline="", encoding="utf-8", errors="surrogateescape") as f:
                w = csv.writer(f)
                w.writerow(["caminho", "tamanho_bytes", "espaco_disco_bytes", "arquivos", "pastas", "modificado",
                            "erro"])
                for n in iter_nodes(self.view_root):
                    if n.is_dir:
                        cell = n.path if not n.path.startswith(("=", "+", "-", "@", "\t", "\r")) else "'" + n.path
                        w.writerow([cell, n.size, n.alloc, n.files, n.dirs,
                                    datetime.fromtimestamp(n.mtime).isoformat(timespec="seconds") if n.mtime else "",
                                    n.error or ""])
            self.status.configure(text=_("CSV exportado: {f}").format(f=fn))
        except OSError as e:
            messagebox.showerror(APP_NAME, _("Erro ao exportar:\n{e}").format(e=e), parent=self.root)

    def open_options(self):
        t = self._t()
        win, fr = self._dialog(_("Opções"))
        same_fs = tk.BooleanVar(value=self.cfg.get("same_fs", False))
        ttk.Checkbutton(fr, text=_("Não atravessar para outros discos/partições (como du -x)"),
                        variable=same_fs).pack(anchor="w")
        ttk.Label(fr, text=_("Pastas ignoradas na varredura (uma por linha):")).pack(anchor="w", pady=(12, 4))
        txt = tk.Text(fr, width=60, height=7, relief="flat", highlightthickness=1, wrap="none")
        txt.configure(bg=t["entry"], fg=t["fg"], insertbackground=t["fg"], highlightbackground=t["border"])
        self.text_widgets.append(txt)
        txt.insert("1.0", "\n".join(self.cfg.get("excludes", [])))
        txt.pack(fill="both", expand=True)
        row = ttk.Frame(fr)
        row.pack(fill="x", pady=(12, 0))
        ttk.Label(row, text=_("Máximo de itens exibidos por pasta:")).pack(side="left")
        maxc = tk.StringVar(value=str(self.cfg.get("max_children", 500)))
        ttk.Spinbox(row, from_=50, to=100000, increment=100, textvariable=maxc, width=8).pack(side="left", padx=6)
        anim = tk.BooleanVar(value=self.cfg.get("fx_anim", True))
        ttk.Checkbutton(fr, text=_("Efeitos animados nos temas Cyber e Midnight"),
                        variable=anim).pack(anchor="w", pady=(10, 0))
        ttk.Label(fr, text=_("Mudanças nas pastas ignoradas valem a partir da próxima varredura."),
                  style="Muted.TLabel").pack(anchor="w", pady=(10, 0))

        def ok():
            self.cfg["same_fs"] = bool(same_fs.get())
            self.cfg["excludes"] = [ln.strip() for ln in txt.get("1.0", "end").splitlines() if ln.strip()]
            try:
                self.cfg["max_children"] = max(50, int(maxc.get()))
            except ValueError:
                pass
            self.cfg["fx_anim"] = bool(anim.get())
            save_config(self.cfg)
            win.destroy()
            self._rebuild(keep_open=True)
            self._stop_fx()
            self._draw_chart()
            self._start_fx()

        btns = ttk.Frame(fr)
        btns.pack(fill="x", pady=(14, 0))
        ttk.Button(btns, text=_("Salvar"), style="Accent.TButton", command=ok).pack(side="right")
        ttk.Button(btns, text=_("Cancelar"), command=win.destroy).pack(side="right", padx=6)

    def show_shortcuts(self):
        lines = [("Ctrl+O", _("Escolher pasta")), ("Ctrl+R", _("Reescanear tudo")),
                 ("F5", _("Reescanear seleção")), ("Enter", _("Entrar na pasta selecionada")),
                 ("Backspace", _("Subir um nível")), ("Del", _("Mover para a Lixeira")),
                 ("Shift+Del", _("Excluir permanentemente")), ("F2", _("Renomear")),
                 ("Alt+Enter", _("Propriedades")),
                 ("Ctrl+T", _("Alternar tema")), ("Esc", _("Parar varredura"))]
        win, fr = self._dialog(_("Atalhos"))
        for r, (k, v) in enumerate(lines):
            ttk.Label(fr, text=k, style="Sub.TLabel", font=self.font_mono_bold).grid(row=r, column=0, sticky="w",
                                                                                   padx=(0, 16), pady=1)
            ttk.Label(fr, text=v).grid(row=r, column=1, sticky="w", pady=1)
        ttk.Label(fr, text=_("Clique nos cabeçalhos para ordenar."), style="Muted.TLabel").grid(
            row=len(lines), column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Button(fr, text=_("Fechar"), command=win.destroy).grid(row=len(lines) + 1, column=1, sticky="e",
                                                                   pady=(12, 0))

    def show_about(self):
        win, fr = self._dialog(_("Sobre o {app}").format(app=APP_NAME))
        head = ttk.Frame(fr)
        head.pack(anchor="w", fill="x", pady=(0, 10))
        about_icons = icon_paths((128,))
        if about_icons:
            try:
                win._about_icon = tk.PhotoImage(file=about_icons[0])
                ttk.Label(head, image=win._about_icon).pack(side="left", padx=(0, 14))
            except tk.TclError:
                pass
        box = ttk.Frame(head)
        box.pack(side="left", anchor="center")
        ttk.Label(box, text=APP_NAME, style="Header.TLabel").pack(anchor="w")
        ttk.Label(box, text=_("Versão {v}").format(v=APP_VERSION), style="Muted.TLabel").pack(anchor="w")
        ttk.Label(fr, wraplength=440, justify="left",
                  text=_("Analisador de espaço em disco para Linux. Mostra o que ocupa espaço em cada pasta, "
                         "os maiores arquivos e os tipos que mais pesam, e ajuda a liberar disco com segurança "
                         "(Lixeira, bloqueio de caminhos do sistema e de discos montados).")).pack(anchor="w")
        ttk.Label(fr, wraplength=440, justify="left", style="Muted.TLabel",
                  text=_("Feito em Python + Tkinter, sem dependências externas.")).pack(anchor="w", pady=(6, 12))

        grid = ttk.Frame(fr)
        grid.pack(anchor="w", fill="x")
        ttk.Label(grid, text=_("Autor:"), style="Muted.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 10))
        ttk.Label(grid, text=APP_AUTHOR).grid(row=0, column=1, sticky="w")
        ttk.Label(grid, text="GitHub:", style="Muted.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 10), pady=2)
        if GITHUB_URL:
            link = ttk.Label(grid, text=GITHUB_URL, style="Link.TLabel", cursor="hand2")
            link.bind("<Button-1>", lambda e: self.open_url(GITHUB_URL))
        else:
            link = ttk.Label(grid, text=_("em breve"), style="Muted.TLabel")
        link.grid(row=1, column=1, sticky="w", pady=2)
        ttk.Label(grid, text=_("Licença:"), style="Muted.TLabel").grid(row=2, column=0, sticky="w", padx=(0, 10))
        ttk.Label(grid, text="MIT").grid(row=2, column=1, sticky="w")
        ttk.Label(grid, text=_("Sistema:"), style="Muted.TLabel").grid(row=3, column=0, sticky="w", padx=(0, 10), pady=2)
        ttk.Label(grid, text=f"Python {sys.version.split()[0]} • Tk {tk.TkVersion}").grid(row=3, column=1, sticky="w")

        ttk.Label(fr, wraplength=440, justify="left", style="Muted.TLabel",
                  text=_("\"TreeSize\" é marca da JAM Software GmbH; este projeto não tem relação com ela.")
                  ).pack(anchor="w", pady=(12, 0))
        ttk.Button(fr, text=_("Fechar"), command=win.destroy).pack(anchor="e", pady=(12, 0))

    def on_close(self):
        if self.busy == "delete" and not messagebox.askyesno(
                APP_NAME, _("Uma exclusão está em andamento. Fechar agora pode deixar a pasta apagada pela "
                            "metade.\n\nFechar mesmo assim?"), icon="warning", default="no", parent=self.root):
            return
        self.cancel.set()
        self._stop_fx()
        self.cfg["geometry"] = self.root.winfo_geometry()
        save_config(self.cfg)
        self.root.destroy()


# ----------------------------------------------------------------------------
# Traduções (chave = texto em português)
# ----------------------------------------------------------------------------
TR = {
    "en": {
        "{app} — espaço em disco": "{app} — disk space",
        "Escuro": "Dark", "Claro": "Light",
        "Escolher pasta…": "Choose folder…", "Escanear": "Scan", "Reescanear tudo": "Rescan all",
        "Exportar pastas para CSV…": "Export folders to CSV…", "Sair": "Quit", "Arquivo": "File",
        "Tema": "Theme", "Unidade: {u}": "Unit: {u}",
        "Tamanho dos arquivos (aparente)": "File size (apparent)",
        "Espaço ocupado em disco (alocado)": "Space used on disk (allocated)", "Exibir": "View",
        "Opções…": "Options…", "Idioma": "Idioma", "Ferramentas": "Tools", "Atalhos": "Shortcuts",
        "Sobre o {app}": "About {app}", "Ajuda": "Help",
        "Abrir": "Open", "Mostrar no gerenciador de arquivos": "Show in file manager",
        "Abrir terminal aqui": "Open terminal here", "Copiar caminho": "Copy path",
        "Entrar nesta pasta": "Enter this folder", "Subir um nível": "Up one level", "Reescanear": "Rescan",
        "Mover para a Lixeira": "Move to Trash", "Excluir permanentemente": "Delete permanently",
        "Propriedades": "Properties", "Pasta…": "Folder…", "Subir": "Up", "Unidade": "Unit",
        "Escolha uma pasta e clique em Escanear.": "Choose a folder and click Scan.", "Parar": "Stop",
        "Nenhuma pasta escaneada": "No folder scanned", "Árvore de pastas": "Folder tree",
        "Filtrar nome:": "Filter name:", "Quantidade:": "Count:", "Atualizar": "Refresh",
        "Tamanho": "Size", "% do total": "% of total", "Modificado": "Modified", "Pasta": "Folder",
        "Arquivo": "File", "Maiores arquivos": "Largest files", "Extensão": "Extension",
        "Arquivos": "Files", "Tipos de arquivo": "File types",
        "Aguarde a operação atual terminar.": "Please wait for the current operation to finish.",
        "… mais {n} itens menores": "… {n} more smaller items",
        "espaço em disco": "disk space", "tamanho dos arquivos": "file size", "Total: {size}": "Total: {size}",
        "{n} arquivos": "{n} files", "{n} pastas": "{n} folders", "modo: {m}": "mode: {m}",
        "Nome": "Name", "% da pasta pai": "% of parent", "Pastas": "Folders",
        "(+{n} selecionados, total {size})": "(+{n} selected, total {size})",
        "Escolha a pasta para analisar": "Choose the folder to analyze",
        "Pasta não encontrada:\n{p}": "Folder not found:\n{p}", "Escaneando {p} …": "Scanning {p} …",
        "Falha ao escanear:\n{e}": "Scan failed:\n{e}", "Reescaneando …": "Rescanning …",
        "Escaneando… {n} itens   {p}": "Scanning… {n} items   {p}",
        "Concluído: {n} itens em {s} s.": "Done: {n} items in {s} s.",
        "Reescaneado: {n} itens em {s} s.": "Rescanned: {n} items in {s} s.",
        "Varredura cancelada.": "Scan cancelled.", "Erro.": "Error.",
        "A pasta pai não foi escaneada.\nEscanear {p}?": "The parent folder was not scanned.\nScan {p}?",
        "Item não exibido (fora do limite de itens por pasta).":
            "Item not shown (beyond the per-folder item limit).",
        "Não foi possível executar {cmd}:\n{e}": "Could not run {cmd}:\n{e}",
        "Nenhum emulador de terminal encontrado.": "No terminal emulator found.",
        "{n} caminho(s) copiado(s).": "{n} path(s) copied.",
        "pasta do sistema operacional": "operating system folder",
        "Renomear": "Rename", "Copiar nome": "Copy name", "Copiar diretório pai": "Copy parent directory",
        "{n} nome(s) copiado(s).": "{n} name(s) copied.",
        "{n} diretório(s) copiado(s).": "{n} directory(ies) copied.",
        "Selecione um único item para renomear.": "Select a single item to rename.",
        "Não dá para renomear a pasta raiz da varredura.\nRenomeie-a pelo gerenciador de arquivos e escaneie de novo.":
            "The scan's root folder can't be renamed here.\nRename it in your file manager and scan again.",
        "Renomeação bloqueada — {reason}:\n{p}": "Rename blocked — {reason}:\n{p}",
        "Renomear — {name}": "Rename — {name}", "Novo nome:": "New name:",
        "O nome não pode ficar vazio.": "The name can't be empty.",
        "O nome não pode conter “/”.": "The name can't contain “/”.",
        "Nome inválido.": "Invalid name.",
        "Nome muito longo (máximo 255 bytes).": "Name too long (255 bytes maximum).",
        "Já existe um item com esse nome nesta pasta.": "An item with that name already exists in this folder.",
        "Não foi possível renomear: {err}": "Could not rename: {err}",
        "Renomeado: {old} → {new}": "Renamed: {old} → {new}",
        "Não dá para excluir a pasta exibida no topo.\nUse ▲ Subir e selecione-a a partir da pasta pai.":
            "You can't delete the folder shown at the top.\nUse ▲ Up and select it from its parent folder.",
        "Exclusão bloqueada — {r}:\n{p}": "Deletion blocked — {r}:\n{p}",
        "O item mudou desde a varredura. Reescaneie (F5) antes:\n{p}":
            "The item changed since the scan. Rescan (F5) first:\n{p}",
        "… e mais {n}": "… and {n} more",
        "EXCLUIR PERMANENTEMENTE {n} item(ns) ({size})?\n\n{lst}\n\nEsta ação NÃO pode ser desfeita.":
            "PERMANENTLY DELETE {n} item(s) ({size})?\n\n{lst}\n\nThis action CANNOT be undone.",
        "Mover {n} item(ns) ({size}) para a Lixeira?\n\n{lst}": "Move {n} item(s) ({size}) to the Trash?\n\n{lst}",
        "Excluindo…": "Deleting…", "Movendo para a Lixeira…": "Moving to Trash…",
        "{n} item(ns) excluído(s) — {size} liberados.": "{n} item(s) deleted — {size} freed.",
        "{n} item(ns) enviado(s) para a Lixeira — {size} liberados.": "{n} item(s) moved to Trash — {size} freed.",
        "Alguns itens falharam:": "Some items failed:",
        "Dica: itens de outro usuário/root exigem permissão.":
            "Tip: items owned by another user/root require permission.",
        "Caminho": "Path", "Tipo": "Type", "Link simbólico": "Symbolic link",
        "Tamanho dos arquivos": "File size", "Espaço em disco": "Disk space", "Subpastas": "Subfolders",
        "Dono / grupo": "Owner / group", "Permissões": "Permissions", "Acessado": "Accessed",
        "Aponta para": "Points to", "Erro": "Error", "Erro de leitura": "Read error",
        "Propriedades — {name}": "Properties — {name}", "Fechar": "Close", "(sem extensão)": "(no extension)",
        "Escolha uma pasta e clique em Escanear": "Choose a folder and click Scan",
        "Pasta vazia.": "Empty folder.", "Outros ({n} item)": "Others ({n} item)",
        "Outros ({n} itens)": "Others ({n} items)",
        "Clique: localizar  •  Duplo clique: entrar na pasta": "Click: locate  •  Double-click: open folder",
        "Disco: informação indisponível": "Disk: information unavailable", "Disco {mp}": "Disk {mp}",
        "Usado {size} ({p}%)": "Used {size} ({p}%)", "Livre {size}": "Free {size}", "Total {size}": "Total {size}",
        "Todos": "All", "CSV exportado: {f}": "CSV exported: {f}", "Erro ao exportar:\n{e}": "Export error:\n{e}",
        "Opções": "Options",
        "Não atravessar para outros discos/partições (como du -x)":
            "Don't cross into other disks/partitions (like du -x)",
        "Pastas ignoradas na varredura (uma por linha):": "Folders skipped while scanning (one per line):",
        "Máximo de itens exibidos por pasta:": "Maximum items shown per folder:",
        "Efeitos animados nos temas Cyber e Midnight": "Animated effects in the Cyber and Midnight themes",
        "Mudanças nas pastas ignoradas valem a partir da próxima varredura.":
            "Changes to skipped folders apply from the next scan.",
        "Salvar": "Save", "Cancelar": "Cancel", "Escolher pasta": "Choose folder",
        "Reescanear seleção": "Rescan selection", "Entrar na pasta selecionada": "Enter the selected folder",
        "Alternar tema": "Switch theme", "Parar varredura": "Stop scan",
        "Clique nos cabeçalhos para ordenar.": "Click the column headers to sort.",
        "Versão {v}": "Version {v}",
        "Analisador de espaço em disco para Linux. Mostra o que ocupa espaço em cada pasta, os maiores arquivos e "
        "os tipos que mais pesam, e ajuda a liberar disco com segurança (Lixeira, bloqueio de caminhos do sistema "
        "e de discos montados).":
            "Disk space analyzer for Linux. Shows what takes up space in each folder, the largest files and the "
            "heaviest file types, and helps you free up disk safely (Trash, protection for system paths and "
            "mounted disks).",
        "Feito em Python + Tkinter, sem dependências externas.": "Built with Python + Tkinter, no external "
                                                                 "dependencies.",
        "Autor:": "Author:", "em breve": "coming soon", "Licença:": "License:", "Sistema:": "System:",
        "\"TreeSize\" é marca da JAM Software GmbH; este projeto não tem relação com ela.":
            "\"TreeSize\" is a trademark of JAM Software GmbH; this project is not affiliated with it.",
        "Uma exclusão está em andamento. Fechar agora pode deixar a pasta apagada pela metade.\n\n"
        "Fechar mesmo assim?":
            "A deletion is in progress. Closing now may leave the folder half deleted.\n\nClose anyway?",
        "caminho protegido do sistema": "protected system path",
        "pasta pessoal de um usuário": "a user's home folder",
        "arquivo de sistema (o app está rodando como root)": "system file (the app is running as root)",
        "é um ponto de montagem (desmonte antes)": "it is a mount point (unmount it first)",
        "contém outro disco/partição montado dentro (a exclusão apagaria dados dele)":
            "another disk/partition is mounted inside it (deleting would erase its data)",
        "{n} item(ns) não removido(s). Ex.: {ex}": "{n} item(s) not removed. E.g.: {ex}",
        "item está em outro disco/partição que a Lixeira; use exclusão permanente ou instale o 'gio' (glib2) / "
        "'trash-cli'":
            "item is on a different disk/partition than the Trash; use permanent deletion or install 'gio' "
            "(glib2) / 'trash-cli'",
    },
    "es": {
        "{app} — espaço em disco": "{app} — espacio en disco",
        "Escuro": "Oscuro", "Claro": "Claro",
        "Escolher pasta…": "Elegir carpeta…", "Escanear": "Escanear", "Reescanear tudo": "Reescanear todo",
        "Exportar pastas para CSV…": "Exportar carpetas a CSV…", "Sair": "Salir", "Arquivo": "Archivo",
        "Tema": "Tema", "Unidade: {u}": "Unidad: {u}",
        "Tamanho dos arquivos (aparente)": "Tamaño de los archivos (aparente)",
        "Espaço ocupado em disco (alocado)": "Espacio ocupado en disco (asignado)", "Exibir": "Ver",
        "Opções…": "Opciones…", "Idioma": "Idioma", "Ferramentas": "Herramientas", "Atalhos": "Atajos",
        "Sobre o {app}": "Acerca de {app}", "Ajuda": "Ayuda",
        "Abrir": "Abrir", "Mostrar no gerenciador de arquivos": "Mostrar en el gestor de archivos",
        "Abrir terminal aqui": "Abrir terminal aquí", "Copiar caminho": "Copiar ruta",
        "Entrar nesta pasta": "Entrar en esta carpeta", "Subir um nível": "Subir un nivel",
        "Reescanear": "Reescanear", "Mover para a Lixeira": "Mover a la Papelera",
        "Excluir permanentemente": "Eliminar permanentemente", "Propriedades": "Propiedades",
        "Pasta…": "Carpeta…", "Subir": "Subir", "Unidade": "Unidad",
        "Escolha uma pasta e clique em Escanear.": "Elige una carpeta y haz clic en Escanear.", "Parar": "Detener",
        "Nenhuma pasta escaneada": "Ninguna carpeta escaneada", "Árvore de pastas": "Árbol de carpetas",
        "Filtrar nome:": "Filtrar nombre:", "Quantidade:": "Cantidad:", "Atualizar": "Actualizar",
        "Tamanho": "Tamaño", "% do total": "% del total", "Modificado": "Modificado", "Pasta": "Carpeta",
        "Arquivo": "Archivo", "Maiores arquivos": "Archivos más grandes", "Extensão": "Extensión",
        "Arquivos": "Archivos", "Tipos de arquivo": "Tipos de archivo",
        "Aguarde a operação atual terminar.": "Espera a que termine la operación actual.",
        "… mais {n} itens menores": "… {n} elementos menores más",
        "espaço em disco": "espacio en disco", "tamanho dos arquivos": "tamaño de los archivos",
        "Total: {size}": "Total: {size}", "{n} arquivos": "{n} archivos", "{n} pastas": "{n} carpetas",
        "modo: {m}": "modo: {m}", "Nome": "Nombre", "% da pasta pai": "% de la carpeta padre", "Pastas": "Carpetas",
        "(+{n} selecionados, total {size})": "(+{n} seleccionados, total {size})",
        "Escolha a pasta para analisar": "Elige la carpeta a analizar",
        "Pasta não encontrada:\n{p}": "Carpeta no encontrada:\n{p}", "Escaneando {p} …": "Escaneando {p} …",
        "Falha ao escanear:\n{e}": "Error al escanear:\n{e}", "Reescaneando …": "Reescaneando …",
        "Escaneando… {n} itens   {p}": "Escaneando… {n} elementos   {p}",
        "Concluído: {n} itens em {s} s.": "Listo: {n} elementos en {s} s.",
        "Reescaneado: {n} itens em {s} s.": "Reescaneado: {n} elementos en {s} s.",
        "Varredura cancelada.": "Escaneo cancelado.", "Erro.": "Error.",
        "A pasta pai não foi escaneada.\nEscanear {p}?": "La carpeta padre no fue escaneada.\n¿Escanear {p}?",
        "Item não exibido (fora do limite de itens por pasta).":
            "Elemento no mostrado (fuera del límite de elementos por carpeta).",
        "Não foi possível executar {cmd}:\n{e}": "No se pudo ejecutar {cmd}:\n{e}",
        "Nenhum emulador de terminal encontrado.": "No se encontró ningún emulador de terminal.",
        "{n} caminho(s) copiado(s).": "{n} ruta(s) copiada(s).",
        "pasta do sistema operacional": "carpeta del sistema operativo",
        "Renomear": "Renombrar", "Copiar nome": "Copiar nombre", "Copiar diretório pai": "Copiar directorio padre",
        "{n} nome(s) copiado(s).": "{n} nombre(s) copiado(s).",
        "{n} diretório(s) copiado(s).": "{n} directorio(s) copiado(s).",
        "Selecione um único item para renomear.": "Selecciona un solo elemento para renombrar.",
        "Não dá para renomear a pasta raiz da varredura.\nRenomeie-a pelo gerenciador de arquivos e escaneie de novo.":
            "No se puede renombrar la carpeta raíz del escaneo.\nRenómbrala en tu gestor de archivos y escanea de nuevo.",
        "Renomeação bloqueada — {reason}:\n{p}": "Renombrado bloqueado — {reason}:\n{p}",
        "Renomear — {name}": "Renombrar — {name}", "Novo nome:": "Nuevo nombre:",
        "O nome não pode ficar vazio.": "El nombre no puede estar vacío.",
        "O nome não pode conter “/”.": "El nombre no puede contener “/”.",
        "Nome inválido.": "Nombre no válido.",
        "Nome muito longo (máximo 255 bytes).": "Nombre demasiado largo (máximo 255 bytes).",
        "Já existe um item com esse nome nesta pasta.": "Ya existe un elemento con ese nombre en esta carpeta.",
        "Não foi possível renomear: {err}": "No se pudo renombrar: {err}",
        "Renomeado: {old} → {new}": "Renombrado: {old} → {new}",
        "Não dá para excluir a pasta exibida no topo.\nUse ▲ Subir e selecione-a a partir da pasta pai.":
            "No se puede eliminar la carpeta mostrada arriba.\nUsa ▲ Subir y selecciónala desde la carpeta padre.",
        "Exclusão bloqueada — {r}:\n{p}": "Eliminación bloqueada — {r}:\n{p}",
        "O item mudou desde a varredura. Reescaneie (F5) antes:\n{p}":
            "El elemento cambió desde el escaneo. Reescanea (F5) antes:\n{p}",
        "… e mais {n}": "… y {n} más",
        "EXCLUIR PERMANENTEMENTE {n} item(ns) ({size})?\n\n{lst}\n\nEsta ação NÃO pode ser desfeita.":
            "¿ELIMINAR PERMANENTEMENTE {n} elemento(s) ({size})?\n\n{lst}\n\nEsta acción NO se puede deshacer.",
        "Mover {n} item(ns) ({size}) para a Lixeira?\n\n{lst}":
            "¿Mover {n} elemento(s) ({size}) a la Papelera?\n\n{lst}",
        "Excluindo…": "Eliminando…", "Movendo para a Lixeira…": "Moviendo a la Papelera…",
        "{n} item(ns) excluído(s) — {size} liberados.": "{n} elemento(s) eliminado(s) — {size} liberados.",
        "{n} item(ns) enviado(s) para a Lixeira — {size} liberados.":
            "{n} elemento(s) enviado(s) a la Papelera — {size} liberados.",
        "Alguns itens falharam:": "Algunos elementos fallaron:",
        "Dica: itens de outro usuário/root exigem permissão.":
            "Consejo: los elementos de otro usuario/root requieren permiso.",
        "Caminho": "Ruta", "Tipo": "Tipo", "Link simbólico": "Enlace simbólico",
        "Tamanho dos arquivos": "Tamaño de los archivos", "Espaço em disco": "Espacio en disco",
        "Subpastas": "Subcarpetas", "Dono / grupo": "Propietario / grupo", "Permissões": "Permisos",
        "Acessado": "Accedido", "Aponta para": "Apunta a", "Erro": "Error", "Erro de leitura": "Error de lectura",
        "Propriedades — {name}": "Propiedades — {name}", "Fechar": "Cerrar", "(sem extensão)": "(sin extensión)",
        "Escolha uma pasta e clique em Escanear": "Elige una carpeta y haz clic en Escanear",
        "Pasta vazia.": "Carpeta vacía.", "Outros ({n} item)": "Otros ({n} elemento)",
        "Outros ({n} itens)": "Otros ({n} elementos)",
        "Clique: localizar  •  Duplo clique: entrar na pasta": "Clic: localizar  •  Doble clic: entrar en la carpeta",
        "Disco: informação indisponível": "Disco: información no disponible", "Disco {mp}": "Disco {mp}",
        "Usado {size} ({p}%)": "Usado {size} ({p}%)", "Livre {size}": "Libre {size}", "Total {size}": "Total {size}",
        "Todos": "Todos", "CSV exportado: {f}": "CSV exportado: {f}", "Erro ao exportar:\n{e}": "Error al exportar:\n{e}",
        "Opções": "Opciones",
        "Não atravessar para outros discos/partições (como du -x)":
            "No pasar a otros discos/particiones (como du -x)",
        "Pastas ignoradas na varredura (uma por linha):": "Carpetas ignoradas en el escaneo (una por línea):",
        "Máximo de itens exibidos por pasta:": "Máximo de elementos mostrados por carpeta:",
        "Efeitos animados nos temas Cyber e Midnight": "Efectos animados en los temas Cyber y Midnight",
        "Mudanças nas pastas ignoradas valem a partir da próxima varredura.":
            "Los cambios en las carpetas ignoradas se aplican desde el próximo escaneo.",
        "Salvar": "Guardar", "Cancelar": "Cancelar", "Escolher pasta": "Elegir carpeta",
        "Reescanear seleção": "Reescanear selección", "Entrar na pasta selecionada": "Entrar en la carpeta seleccionada",
        "Alternar tema": "Cambiar tema", "Parar varredura": "Detener escaneo",
        "Clique nos cabeçalhos para ordenar.": "Haz clic en los encabezados para ordenar.",
        "Versão {v}": "Versión {v}",
        "Analisador de espaço em disco para Linux. Mostra o que ocupa espaço em cada pasta, os maiores arquivos e "
        "os tipos que mais pesam, e ajuda a liberar disco com segurança (Lixeira, bloqueio de caminhos do sistema "
        "e de discos montados).":
            "Analizador de espacio en disco para Linux. Muestra qué ocupa espacio en cada carpeta, los archivos "
            "más grandes y los tipos que más pesan, y ayuda a liberar disco con seguridad (Papelera, bloqueo de "
            "rutas del sistema y de discos montados).",
        "Feito em Python + Tkinter, sem dependências externas.": "Hecho con Python + Tkinter, sin dependencias "
                                                                 "externas.",
        "Autor:": "Autor:", "em breve": "próximamente", "Licença:": "Licencia:", "Sistema:": "Sistema:",
        "\"TreeSize\" é marca da JAM Software GmbH; este projeto não tem relação com ela.":
            "\"TreeSize\" es una marca de JAM Software GmbH; este proyecto no tiene relación con ella.",
        "Uma exclusão está em andamento. Fechar agora pode deixar a pasta apagada pela metade.\n\n"
        "Fechar mesmo assim?":
            "Hay una eliminación en curso. Cerrar ahora puede dejar la carpeta borrada a medias.\n\n"
            "¿Cerrar de todos modos?",
        "caminho protegido do sistema": "ruta protegida del sistema",
        "pasta pessoal de um usuário": "carpeta personal de un usuario",
        "arquivo de sistema (o app está rodando como root)": "archivo del sistema (la app se ejecuta como root)",
        "é um ponto de montagem (desmonte antes)": "es un punto de montaje (desmóntalo antes)",
        "contém outro disco/partição montado dentro (a exclusão apagaria dados dele)":
            "contiene otro disco/partición montado dentro (eliminar borraría sus datos)",
        "{n} item(ns) não removido(s). Ex.: {ex}": "{n} elemento(s) no eliminado(s). Ej.: {ex}",
        "item está em outro disco/partição que a Lixeira; use exclusão permanente ou instale o 'gio' (glib2) / "
        "'trash-cli'":
            "el elemento está en otro disco/partición que la Papelera; usa eliminación permanente o instala "
            "'gio' (glib2) / 'trash-cli'",
    },
}


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else None
    if path in ("-h", "--help"):
        print(__doc__)
        return
    root = tk.Tk(className="tuxsize")
    App(root, path)
    root.mainloop()


if __name__ == "__main__":
    main()
