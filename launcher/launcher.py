"""Super Mario 3D World x Archipelago - the launcher. It downloads Super3D (its official release, checked), puts the
Archipelago build in, sets the game up from the player's own dump with Super3D's own setup tool, builds the title
screen, installs the apworld, then fills in the server and slot and starts the game. Each part is skipped when it is
already done, so Set up can be pressed again at any time (after a cancel, an error, or a new launcher).

Run from source:  python launcher/launcher.py            (payload first: launcher/build_launcher.py)
Without a window: launcher.py --setup <config.json>      (prints the progress; exit 0 when it worked)
"""
import contextlib
import ctypes
import hashlib
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import threading
import traceback
import urllib.request
import zipfile

VERSION = "0.1.2"
REPO = "Boi-027/SM3DWArchipelago"
# The Super3D release the Archipelago build is made from. Another version's game code and program don't fit it.
S3D_VERSION = "0.7.0"
S3D_URL = "https://github.com/vfjoo888/Super3D/releases/download/v0.7.0/Super3D-v0.7.0-Windows-x64.zip"
S3D_SHA = "7d718160738cc4619ee139460b81e4d127b4a2c8759393276fd40138a0a466e6"
GAME_BUILD_ID = "635FE25C7CB69847F41B49F19CD9AA8942BF1B50"  # 1.2.2: the hooks' addresses are this version's
NEED_GB = 10  # the game files copied, and the compiler's work files

FROZEN = getattr(sys, "frozen", False)
BASE = sys._MEIPASS if FROZEN else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAYLOAD = os.path.join(BASE, "launcher", "payload")
HERE = os.path.dirname(os.path.abspath(sys.executable if FROZEN else __file__))
CONFIG = os.environ.get("SM3DW_AP_LAUNCHER_CONFIG") or \
    os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "SM3DW AP Launcher", "config.json")
NO_WINDOW = 0x08000000
EXES = ("Super3D.exe", "Super3D-launcher.exe")  # one program under two names: Super3D's launcher runs the game itself


class SetupError(Exception):
    """what to tell the player"""


class Cancelled(Exception):
    pass


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


# ---- the player's choices ----
def load_config():
    try:
        cfg = json.loads(read_text(CONFIG) or "{}")
    except ValueError:
        cfg = {}
    cfg.setdefault("folder", os.path.join(HERE, "Super3D"))
    cfg.setdefault("dump", "")
    cfg.setdefault("archipelago", default_archipelago())
    return cfg


def save_config(cfg):
    write_text(CONFIG, json.dumps(cfg, indent=2))


def default_archipelago():
    for p in (r"C:\ProgramData\Archipelago", os.path.expandvars(r"%LOCALAPPDATA%\Archipelago")):
        if os.path.exists(os.path.join(p, "ArchipelagoLauncher.exe")):
            return p
    return ""


def pick_folder(path):
    """The Super3D folder meant by a picked one: itself when it is one (or empty), else a Super3D folder in it."""
    path = os.path.normpath(path)
    if os.path.exists(os.path.join(path, "Super3D.exe")) or not os.path.isdir(path) or not os.listdir(path):
        return path
    return os.path.join(path, "Super3D")


def _dirs(path):
    try:
        return [e.path for e in os.scandir(path) if e.is_dir()][:60]
    except OSError:
        return []


def find_dump(path):
    """(exefs, romfs) for a picked folder: in it, beside it (exefs itself picked), or one or two folders down."""
    if not path or not os.path.isdir(path):
        return None
    below = _dirs(path)
    for p in [path, os.path.dirname(path)] + below + [d for b in below for d in _dirs(b)]:
        exefs, romfs = os.path.join(p, "exefs"), os.path.join(p, "romfs")
        if os.path.isfile(os.path.join(exefs, "main")) and os.path.isdir(romfs):
            return exefs, romfs
    return None


def dump_problem(path):
    """"" when the dump can be used, else why not"""
    if not path:
        return "Choose your game dump: the folder that holds exefs and romfs"
    found = find_dump(path)
    if not found:
        return "No exefs and romfs folders there"
    with open(os.path.join(found[0], "main"), "rb") as f:
        head = f.read(0x60)
    if head[:4] != b"NSO0":
        return "exefs/main isn't a Switch program: dump the game again as an extracted ExeFS"
    if head[0x40:0x54].hex().upper() != GAME_BUILD_ID:
        return "Another version of the game: this needs 1.2.2 (the exefs of the update)"
    if not os.path.isfile(os.path.join(found[1], "LayoutData", "TitleLogo.szs")):
        return "The romfs folder is incomplete"
    return ""


# ---- where things stand ----
def data_dir(cfg):
    return os.path.join(cfg["folder"], "data")


def payload(name):
    return os.path.join(PAYLOAD, name)


def title_stamp(cfg):
    return os.path.join(data_dir(cfg), "mods", "Archipelago", ".launcher-version")


def folder_version(cfg):
    if not os.path.exists(os.path.join(cfg["folder"], "Super3D.exe")):
        return ""
    return read_text(os.path.join(cfg["folder"], "VERSION")).strip() or "unknown"


def emit_path(cfg):
    return os.path.join(cfg["folder"], "game-build", "recomp", "emit.py")


def build_installed(cfg):
    mine = sha256(payload("Super3D.exe"))
    paths = [os.path.join(cfg["folder"], n) for n in EXES]
    return all(os.path.exists(p) and sha256(p) == mine for p in paths) and \
        read_text(emit_path(cfg)) == read_text(payload("emit.py")) and \
        not re.search(r"(?m)^repo=\S", read_text(os.path.join(cfg["folder"], "update.ini")))


def game_ready(cfg):
    """Super3D's own answer (setup_game.py check: a line for each step left): its setup is complete and made by this
    Archipelago build. Its "menu" step is another game's and is never done for this one."""
    found = find_dump(cfg["dump"])
    if not found or not os.path.exists(os.path.join(data_dir(cfg), "game", "super3d_game.dll")):
        return False
    p = _run_setup(cfg, "check", found)
    left = [line for line in p.communicate()[0].splitlines() if line.strip() and not line.startswith("menu:")]
    return p.returncode == 0 or (p.returncode == 10 and not left)


def status(cfg):
    """[(key, name, state, text)], state: ok / todo / bad / off"""
    ver, out = folder_version(cfg), []
    have = ver == S3D_VERSION
    if not cfg["folder"].isascii():  # (0.7.0 and 0.8.0 don't find their own files there)
        out.append(("super3d", "Super3D", "bad", "Super3D can't run from a folder with accented letters in its path. Choose "
                    "another one, such as C:\\Games\\Super3D"))
        have = False
    elif have:
        out.append(("super3d", "Super3D", "ok", f"Version {ver}"))
    elif ver:
        out.append(("super3d", "Super3D", "bad", f"That's version {ver}, and this needs {S3D_VERSION}. Options, "
                    "Repair puts it in and keeps your save; or choose another folder"))
    else:
        out.append(("super3d", "Super3D", "todo", f"Version {S3D_VERSION} is downloaded (141 MB)"))
    installed = have and build_installed(cfg)
    out.append(("build", "Archipelago build", *(("ok", "Installed") if installed else ("todo", "Put in on Set up"))))
    problem = dump_problem(cfg["dump"])
    if problem:
        out.append(("game", "Game files", "bad", problem))
    elif installed and game_ready(cfg):
        out.append(("game", "Game files", "ok", "Set up"))
    else:
        out.append(("game", "Game files", "todo", "Set up from your dump"))
    titled = have and read_text(title_stamp(cfg)).strip() == VERSION
    out.append(("title", "Title screen", *(("ok", "Built") if titled else ("todo", "Built from your game files"))))
    ap = cfg["archipelago"]
    if not ap or not os.path.isdir(ap):
        out.append(("apworld", "Archipelago world", "off", "Optional: choose your Archipelago folder"))
    else:
        dest = os.path.join(ap, "custom_worlds", "sm3dw.apworld")
        same = os.path.exists(dest) and sha256(dest) == sha256(payload("sm3dw.apworld"))
        out.append(("apworld", "Archipelago world", *(("ok", "Installed") if same else ("todo", "Installed on Set up"))))
    return out


def ready(st):
    return len(st) > 1 and all(s[2] == "ok" for s in st if s[0] in ("super3d", "build", "game"))


# ---- processes ----
def clean_env():
    """What a program started from a one-file build must not inherit: PyInstaller's own folders."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI", "TCL_", "TK_", "PYTHON"))}
    if FROZEN:
        ctypes.windll.kernel32.SetDllDirectoryW(None)
        env["PATH"] = os.pathsep.join(p for p in env.get("PATH", "").split(os.pathsep) if not p.startswith(BASE))
    return env


def _run_setup(cfg, command, found):
    kit = os.path.join(cfg["folder"], "game-build")
    return subprocess.Popen([os.path.join(kit, "python", "python.exe"), "-u", os.path.join(kit, "setup_game.py"), command,
                             "--exefs", found[0], "--romfs", found[1], "--data-root", data_dir(cfg)],
                            cwd=cfg["folder"], env=dict(clean_env(), PYTHONIOENCODING="utf-8"), creationflags=NO_WINDOW,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace")


def running(cfg):
    """Super3D (or its launcher) from this folder is open: its files can't be replaced."""
    for n in EXES:
        try:
            with open(os.path.join(cfg["folder"], n), "r+b"):
                pass
        except FileNotFoundError:
            pass
        except PermissionError:
            return True
    return False


def inside(path, folder):
    path, folder = (os.path.normcase(os.path.realpath(p)) for p in (path, folder))
    return path == folder or path.startswith(folder + os.sep)


def clear_game(cfg):
    """what Super3D's setup made from the dump (all it makes again), nothing else of data/: not the save, not settings"""
    data = data_dir(cfg)
    state = os.path.join(data, "setup-state.txt")
    try:
        if os.path.exists(state):
            os.remove(state)  # (first: cancelled after this, it is not set up)
        for name in ("game", "analysis", "spirv", "spirv-renodx"):
            if os.path.isdir(os.path.join(data, name)):
                shutil.rmtree(os.path.join(data, name))
        romfs = os.path.join(data, "extract", "romfs")
        if os.path.isjunction(romfs) or os.path.islink(romfs):
            os.unlink(romfs)  # (Super3D can link the dump instead of copying it: the link goes, never what it points to)
        elif os.path.isdir(romfs):
            shutil.rmtree(romfs)
    except OSError as e:
        raise SetupError(f"Couldn't clear the old game files: {e}") from e


# ---- the setup ----
class Setup:
    """run() in a thread of its own; `report(fraction, what)` as it goes, cancel() stops it where it is.
    redo: "" does what's left; "repair" puts every program file in again, whatever Super3D version is there, and builds
    what's missing of the game; "reinstall" builds all of the game again too. The save and settings stay in all of them."""
    SHARE = {"super3d": 0.12, "build": 0.01, "game": 0.83, "title": 0.03, "apworld": 0.01}

    def __init__(self, cfg, report, redo=""):
        self.redo = redo
        self.cfg, self.report, self.stop, self.proc, self.warnings = cfg, report, threading.Event(), None, []

    def cancel(self):
        self.stop.set()
        if self.proc and self.proc.poll() is None:  # (the compilers under it too)
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)], creationflags=NO_WINDOW,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def run(self):
        cfg = self.cfg
        self.report(0, "Checking what's there")
        steps = {s[0]: s for s in status(cfg)}
        for s in steps.values():
            if s[2] == "bad" and not (self.redo and s[0] == "super3d" and cfg["folder"].isascii()):
                raise SetupError(f"{s[1]}: {s[3]}.")
        if running(cfg):
            raise SetupError("Close Super3D first: its files can't be changed while it runs.")
        if self.redo == "reinstall" and inside(find_dump(cfg["dump"])[1], os.path.join(data_dir(cfg), "extract")):
            raise SetupError("Your game dump is inside Super3D's data folder, which Reinstall clears. Move it out first.")
        if self.redo and inside(find_dump(cfg["dump"])[0], os.path.join(cfg["folder"], "game-build")):
            raise SetupError("Your game dump is inside Super3D's game-build folder, which this replaces. Move it out first.")
        if steps["game"][2] != "ok" or self.redo == "reinstall":
            at = cfg["folder"]
            while not os.path.isdir(at) and os.path.dirname(at) != at:
                at = os.path.dirname(at)
            free = shutil.disk_usage(at).free / (1 << 30)
            if free < NEED_GB:
                raise SetupError(f"Not enough room: setting up needs about {NEED_GB} GB there, and {free:.0f} GB is free.")
        done = 0.0
        for key, share in self.SHARE.items():
            if self.stop.is_set():
                raise Cancelled
            if steps[key][2] == "todo" or (self.redo and steps[key][2] != "off"):
                getattr(self, "do_" + key)(lambda f, what, at=done, s=share: self.report(at + s * f, what))
            done += share
        self.report(1, "Ready to play")

    def do_super3d(self, say):
        folder = self.cfg["folder"]
        os.makedirs(folder, exist_ok=True)
        part = os.path.join(folder, "super3d-download.zip")
        h, got = hashlib.sha256(), 0
        req = urllib.request.Request(S3D_URL, headers={"User-Agent": "SM3DW-AP-Launcher"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0) or 1
                while chunk := r.read(1 << 18):
                    if self.stop.is_set():
                        raise Cancelled
                    f.write(chunk)
                    h.update(chunk)
                    got += len(chunk)
                    say(0.7 * got / total, f"Downloading Super3D {S3D_VERSION} ({got >> 20} of {total >> 20} MB)")
            if h.hexdigest() != S3D_SHA:
                raise SetupError("The Super3D download didn't match its checksum, so it wasn't used. Try again.")
            # Over an install: its build kit makes way whole (a leftover of another version would count as part of it), and
            # the kept originals are that version's. The rename fails, with nothing changed, when something there is in use.
            kit, old = os.path.join(folder, "game-build"), os.path.join(folder, "game-build.old")
            shutil.rmtree(old, ignore_errors=True)
            if os.path.exists(kit):
                os.rename(kit, old)
            for name in ("VERSION", *(n.replace(".exe", ".original.exe") for n in EXES)):
                with contextlib.suppress(FileNotFoundError):
                    os.remove(os.path.join(folder, name))
            with zipfile.ZipFile(part) as z:
                # (these last: they are what says the folder is complete)
                last = ("Super3D/Super3D.exe", "Super3D/VERSION")
                names = sorted(z.infolist(), key=lambda i: last.index(i.filename) if i.filename in last else -1)
                for n, info in enumerate(names):
                    if self.stop.is_set():
                        raise Cancelled
                    info.filename = info.filename.removeprefix("Super3D/")
                    if info.filename:
                        z.extract(info, folder)
                    if n % 50 == 0:
                        say(0.7 + 0.3 * n / len(names), "Unpacking Super3D")
            shutil.rmtree(old, ignore_errors=True)
        except OSError as e:
            raise SetupError(f"Couldn't download or unpack Super3D: {e}") from e
        finally:
            if os.path.exists(part):
                os.remove(part)

    def do_build(self, say):
        say(0, "Putting the Archipelago build in")
        folder = self.cfg["folder"]
        for n in EXES:
            p, keep = os.path.join(folder, n), os.path.join(folder, n.replace(".exe", ".original.exe"))
            if not os.path.exists(keep):
                shutil.copy2(p, keep)
            shutil.copy2(payload("Super3D.exe"), p)
        # (kept outside recomp/: every .py in there counts for the game code's build id)
        keep = os.path.join(folder, "game-build", "emit.original.py")
        if not os.path.exists(keep) and "HOOKABLE" not in read_text(emit_path(self.cfg)):
            shutil.copy2(emit_path(self.cfg), keep)
        shutil.copy2(payload("emit.py"), emit_path(self.cfg))
        # Super3D's updater would put a stock program over this one ("Empty: no checks", update.ini)
        ini = os.path.join(folder, "update.ini")
        write_text(ini, re.sub(r"(?m)^repo=.*$", "repo=", read_text(ini)))

    def do_game(self, say):
        found = find_dump(self.cfg["dump"])
        if self.redo == "reinstall":
            say(0, "Clearing the old game files")
            clear_game(self.cfg)
        self.proc = _run_setup(self.cfg, "setup", found)
        tail = []
        for line in self.proc.stdout:
            m = re.match(r"progress ([\d.]+) (.*)", line)
            if m:
                say(float(m[1]), m[2].strip())
            elif line.strip():
                tail = (tail + [line.strip()])[-8:]
        code = self.proc.wait()
        if self.stop.is_set():
            raise Cancelled
        if code:
            raise SetupError("Super3D's setup stopped:\n" + "\n".join(tail))
        # what Super3D's own launcher remembers, so it finds the same files
        ini = os.path.join(data_dir(self.cfg), "launcher.ini")
        if not os.path.exists(ini):
            write_text(ini, f"exefs={found[0]}\nromfs={found[1]}\nromfs_copy=1\n")

    def do_title(self, say):
        say(0, "Building the Archipelago title screen")
        log = os.path.join(data_dir(self.cfg), "ap-title.log")
        args = [find_dump(self.cfg["dump"])[1], data_dir(self.cfg), payload("archipelago.png")]
        me = [sys.executable] if FROZEN else [sys.executable, os.path.abspath(__file__)]
        # (clean_env: the one-file program unpacks itself again)
        self.proc = subprocess.Popen(me + ["--title", log] + args, env=clean_env(), creationflags=NO_WINDOW)
        code = self.proc.wait()
        if self.stop.is_set():
            raise Cancelled
        if code:  # (only looks: the game plays without it)
            self.warnings.append(f"The title screen couldn't be built (see {log}). The game has its own.")
            return
        write_text(title_stamp(self.cfg), VERSION + "\n")

    def do_apworld(self, say):
        say(0, "Installing the Archipelago world")
        dest = os.path.join(self.cfg["archipelago"], "custom_worlds")
        try:
            os.makedirs(dest, exist_ok=True)
            shutil.copy2(payload("sm3dw.apworld"), dest)
        except OSError as e:
            self.warnings.append(f"sm3dw.apworld couldn't be installed ({e}).")


def run_title(log, args):
    """(--title: do_title's process)"""
    tool = os.path.join(BASE, "tools", "ap_title_mod.py")
    sys.argv = [tool] + args
    with open(log, "w", encoding="utf-8") as f, contextlib.redirect_stdout(f), contextlib.redirect_stderr(f):
        try:
            runpy.run_path(tool, run_name="__main__")
            return 0
        except BaseException:
            traceback.print_exc()
            return 1


def restore(cfg):
    """Super3D as it was: its own programs, recompiler and updater back. The save and the game files stay."""
    if running(cfg):
        raise SetupError("Close Super3D first.")
    folder = cfg["folder"]
    keeps = [(os.path.join(folder, n.replace(".exe", ".original.exe")), os.path.join(folder, n)) for n in EXES]
    keeps.append((os.path.join(folder, "game-build", "emit.original.py"), emit_path(cfg)))
    if not all(os.path.exists(k) for k, _ in keeps):
        raise SetupError("Super3D's original files aren't all there, so nothing was changed.")
    for keep, p in keeps:
        os.replace(keep, p)
    ini = os.path.join(folder, "update.ini")
    write_text(ini, re.sub(r"(?m)^repo=.*$", "repo=vfjoo888/Super3D", read_text(ini)))
    shutil.rmtree(os.path.join(data_dir(cfg), "mods", "Archipelago"), ignore_errors=True)


# ---- playing ----
def read_connection(cfg):
    lines = read_text(os.path.join(data_dir(cfg), "archipelago.ini")).splitlines()
    vals = dict(line.split("=", 1) for line in lines if "=" in line)
    return vals.get("server", "archipelago.gg:"), vals.get("slot", "")


def write_connection(cfg, server, slot):
    server, slot = (" ".join(v.split()) for v in (server, slot))
    write_text(os.path.join(data_dir(cfg), "archipelago.ini"), f"server={server}\nslot={slot}\n")


def start(cfg, name="Super3D.exe"):
    env = dict(clean_env(), NX_DATA_ROOT=data_dir(cfg))
    subprocess.Popen([os.path.join(cfg["folder"], name)] + (["--play"] if name == "Super3D.exe" else []),
                     cwd=cfg["folder"], env=env)


def newer_release():
    """the newest release's tag when it is newer than this launcher, else nothing"""
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                                 headers={"User-Agent": "SM3DW-AP-Launcher"})

    def num(v):
        return tuple(int(n) for n in re.findall(r"\d+", v))
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            tag = json.load(r)["tag_name"]
        return tag if num(tag) > num(VERSION) else ""
    except (OSError, ValueError, KeyError):
        return ""


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--title":
        return run_title(sys.argv[2], sys.argv[3:])
    if len(sys.argv) == 3 and sys.argv[1] == "--setup":
        cfg = json.loads(read_text(sys.argv[2]))
        job = Setup(cfg, lambda f, what: print(f"{f * 100:5.1f}% {what}", flush=True))
        try:
            job.run()
        except SetupError as e:
            print("error:", e)
            return 1
        print("\n".join(job.warnings + [f"{s[1]}: {s[2]} - {s[3]}" for s in status(cfg)]))
        return 0
    import ui
    ui.App().mainloop()
    return 0


if __name__ == "__main__":
    sys.modules["launcher"] = sys.modules["__main__"]  # (ui.py imports it: the same module, not a second copy)
    sys.exit(main())
