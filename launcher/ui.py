"""The launcher's window, laid out like Super3D's own: pages down the left, rows in the middle, the selected row's
explanation on the right."""
import ctypes
import os
import queue
import threading
import time
import tkinter as tk
import traceback
import webbrowser
from tkinter import filedialog, font, messagebox

from PIL import Image, ImageDraw, ImageFont, ImageTk

import launcher as L

# Super3D's "Obsidian" theme (overlay_ui.cpp)
BG, CARD, LINE, HOT, SEL = "#0f1218", "#191c24", "#2b2f3a", "#3a2030", "#23262e"
ACCENT, BLUE, TEXT, DIM, OFF = "#f45b93", "#7ac8ff", "#f4f6fa", "#aeb4c2", "#7d8496"
COLOURS = {"ok": "#4ade80", "todo": "#facc15", "bad": "#f87171", "off": "#7d8496"}
W, H = 1180, 740
PAGES = ("Play", "Set up", "Options", "Quit")
X0, X1, X2, X3 = 40, 264, 296, 776  # the pages, the rows
HX0, HX1 = 800, W - 40  # the help panel
HELP = {
    "Play": "Fill in your room's server and your slot name, then press Play.\n\nIn the game, press F1, open the Archipelago "
            "tab and press Connect. Both are filled in there already.\n\nStart a new save file for each seed: everything "
            "your save has already cleared is sent the moment you connect.",
    "Set up": f"Choose your game dump, then press Set up. The first time takes about 20 minutes, and needs {L.NEED_GB} GB "
              "while it works.\n\nIt downloads Super3D from its own GitHub page and checks it, puts the Archipelago build in, "
              "and builds the game from your files. Nothing of the game is downloaded.",
    "Options": "",
}


class App(tk.Tk):
    def __init__(self):
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        super().__init__()
        self.title(f"SM3DW Archipelago Launcher {L.VERSION}")
        self.configure(bg=BG)
        self.geometry(f"{W}x{H}")
        self.resizable(False, False)
        self.iconbitmap(L.payload("launcher.ico"))
        ctypes.windll.gdi32.AddFontResourceExW(L.payload("Nunito-SemiBold.ttf"), 0x10, 0)  # (FR_PRIVATE: here only)
        # (both Nunito files call themselves this: the ExtraBold one is drawn by title(), never loaded beside it)
        body = "Nunito ExtraLight" if "Nunito ExtraLight" in font.families() else "Segoe UI"
        self.f = {"row": (body, -18), "small": (body, -15), "head": (body, -13), "help": (body, -17)}
        self.c = tk.Canvas(self, width=W, height=H, bg=BG, highlightthickness=0)
        self.c.pack()
        self.images, self.q = [], queue.Queue()
        self.cfg = L.load_config()
        server, slot = L.read_connection(self.cfg)
        self.server, self.slot = tk.StringVar(value=server), tk.StringVar(value=slot)
        self.st, self.checking, self.job, self.update_tag = [], False, None, ""
        self.progress, self.what, self.started = 0.0, "", 0.0
        self.page, self.help = "Play", HELP["Play"]
        self.protocol("WM_DELETE_WINDOW", self.quit_app)
        self.refresh(first=True)
        threading.Thread(target=lambda: self.q.put(("update", L.newer_release())), daemon=True).start()
        self.after(80, self.poll)

    # ---- work outside the window's thread ----
    def refresh(self, first=False):
        self.checking = True
        cfg = dict(self.cfg)

        def work():
            try:
                st = L.status(cfg)
            except Exception as e:  # (an unreadable folder: said, not a dead window)
                st = [("super3d", "Super3D", "bad", f"{type(e).__name__}: {e}")]
            self.q.put(("status", cfg, st, first))
        threading.Thread(target=work, daemon=True).start()
        self.draw()

    def poll(self):
        dirty = False
        while not self.q.empty():
            kind, *args = self.q.get()
            if kind == "progress":
                self.progress, self.what = args
                continue
            dirty = True
            if kind == "status":
                if args[0] != self.cfg:  # (a folder changed meanwhile: its own check is on the way)
                    continue
                self.checking, self.st = False, args[1]
                if args[2] and not L.ready(self.st):
                    self.page, self.help = "Set up", HELP["Set up"]
            elif kind == "update":
                self.update_tag = args[0]
            elif kind == "done":
                warnings, self.job = "\n\n".join(self.job.warnings), None
                self.page = "Set up" if args[0] else "Play"
                self.help = args[0] or warnings or HELP["Play"]
                self.refresh()
        if dirty:
            self.draw()
        elif self.job:
            self.draw_progress()
        self.after(80, self.poll)

    def set_up(self, redo=""):
        self.progress, self.what, self.started = 0.0, "Starting", time.time()
        self.job = L.Setup(dict(self.cfg), lambda f, what: self.q.put(("progress", f, what)), redo)

        def work(job=self.job):
            try:
                job.run()
                said = ""
            except L.Cancelled:
                said = "Setup cancelled. What it finished is kept: Set up carries on from there."
            except L.SetupError as e:
                said = str(e)
            except Exception as e:
                traceback.print_exc()
                said = f"Setup stopped: {type(e).__name__}: {e}"
            self.q.put(("done", said))
        threading.Thread(target=work, daemon=True).start()
        self.draw()

    # ---- drawing ----
    def box(self, x0, y0, x1, y1, fill, outline=None, r=8, tag=()):
        s = 3  # (drawn larger and scaled down: smooth corners)
        im = Image.new("RGBA", ((x1 - x0) * s, (y1 - y0) * s))
        ImageDraw.Draw(im).rounded_rectangle((0, 0, im.width - 1, im.height - 1), r * s, fill=fill, outline=outline, width=s)
        ph = ImageTk.PhotoImage(im.resize((x1 - x0, y1 - y0), Image.LANCZOS))
        self.images.append(ph)
        self.c.create_image(x0, y0, image=ph, anchor="nw", tags=tag)

    def text(self, x, y, s, f="row", fill=TEXT, anchor="w", width=0, tag=()):
        return self.c.create_text(x, y, text=s, font=self.f[f], fill=fill, anchor=anchor, width=width, tags=tag)

    def title_text(self, x, y, s, anchor="w"):
        f = ImageFont.truetype(L.payload("Nunito-ExtraBold.ttf"), 30)
        im = Image.new("RGBA", (round(f.getlength(s)) + 4, 44))
        ImageDraw.Draw(im).text((1, 22), s, font=f, fill=TEXT, anchor="lm")
        self.images.append(ImageTk.PhotoImage(im))
        self.c.create_image(x, y, image=self.images[-1], anchor=anchor)

    def fit(self, s, width):
        """a path's end, after "...", when it's too long for its row"""
        m = font.Font(font=self.f["small"])
        if m.measure(s) <= width:
            return s
        while s and m.measure("..." + s) > width:
            s = s[1:]
        return "..." + s

    def click(self, tag, command, help_text=None):
        # (after the click, not in it: Quit destroys the canvas, and Tcl crashes when that happens inside its event)
        self.c.tag_bind(tag, "<Button-1>", lambda e: self.after(1, command))
        self.c.tag_bind(tag, "<Enter>", lambda e: (self.c.config(cursor="hand2"), self.say(help_text)))
        self.c.tag_bind(tag, "<Leave>", lambda e: self.c.config(cursor=""))

    def say(self, s):
        if s:
            self.help = s
            self.c.itemconfig("help", text=s)

    def section(self, y, name):
        self.text(X2, y, name.upper(), "head", DIM)
        self.c.create_line(X2, y + 14, X3, y + 14, fill=LINE)
        return y + 26

    def row(self, y, label, value="", command=None, help_text="", hot=False, enabled=True):
        tag = f"row{y}"
        hot = hot and enabled
        self.box(X2, y, X3, y + 48, HOT if hot else CARD, ACCENT if hot else LINE, tag=tag)
        t = self.text(X2 + 16, y + 24, label, fill=TEXT if enabled else OFF, tag=tag)
        self.text(X3 - 16, y + 24, self.fit(value, X3 - 32 - self.c.bbox(t)[2]), "small", DIM, "e", tag=tag)
        if command and enabled:
            self.click(tag, command, help_text)
        else:
            self.c.tag_bind(tag, "<Enter>", lambda e: self.say(help_text))
        return y + 56

    def entry(self, y, label, var, help_text):
        self.box(X2, y, X3, y + 48, CARD, LINE)
        self.text(X2 + 16, y + 24, label)
        e = tk.Entry(self.c, textvariable=var, font=self.f["row"], bg=BG, fg=TEXT, insertbackground=TEXT, relief="flat",
                     highlightthickness=1, highlightbackground=LINE, highlightcolor=ACCENT)
        e.bind("<FocusIn>", lambda ev: self.say(help_text))
        self.c.create_window(X3 - 10, y + 24, window=e, anchor="e", width=330, height=32)
        return y + 56

    def draw(self):
        for w in self.c.winfo_children():
            w.destroy()
        self.c.delete("all")
        self.images.clear()
        self.c.config(cursor="")
        ok = L.ready(self.st)
        self.title_text(X0, 46, "SUPER MARIO 3D WORLD  ×  ARCHIPELAGO")
        self.text(X0, 80, "Archipelago for Super3D", "small", DIM)
        state = ("todo", "Setting up") if self.job else ("off", "Checking") if self.checking else \
            ("ok", "Ready to play") if ok else ("bad", "Not set up yet")
        t = self.text(W - 42, 46, state[1], "small", DIM, "e")
        x = self.c.bbox(t)[0]
        self.c.create_oval(x - 20, 41, x - 10, 51, fill=COLOURS[state[0]], outline="")
        if self.update_tag:
            self.text(W - 42, 80, f"{self.update_tag} is out: click to get it", "small", BLUE, "e", tag="update")
            self.click("update", lambda: webbrowser.open(f"https://github.com/{L.REPO}/releases/latest"))
        self.c.create_line(X0, 108, W - 40, 108, fill=LINE)
        for i, p in enumerate(PAGES):
            y, tag, sel = 130 + i * 52, f"page{i}", p == self.page
            self.box(X0, y, X1, y + 44, SEL if sel else BG, tag=tag)
            if sel:
                self.c.create_rectangle(X0, y + 11, X0 + 3, y + 33, fill=ACCENT, outline="", tags=tag)
            self.text(X0 + 18, y + 22, p, fill=TEXT if sel else OFF if self.job else DIM, tag=tag)
            if not self.job:
                self.click(tag, lambda p=p: self.go(p))
        self.box(HX0, 130, HX1, H - 40, CARD, LINE)
        self.text(HX0 + 18, 148, self.help, "help", DIM, "nw", HX1 - HX0 - 36, tag="help")
        if self.job:
            self.page_progress()
        else:
            {"Play": self.page_play, "Set up": self.page_setup, "Options": self.page_options}[self.page](ok)

    def go(self, page):
        if page == "Quit":
            return self.quit_app()
        self.page, self.help = page, HELP[page]
        self.draw()

    def page_play(self, ok):
        y = self.section(144, "Connection")
        y = self.entry(y, "Server", self.server, "Your room's address and port, as its page shows them.\n\nFor example: "
                                                 "archipelago.gg:38281")
        y = self.entry(y, "Slot name", self.slot, "The name in your YAML.\n\nIf the room has a password, type it in the "
                                                  "game's Archipelago tab. It's never saved.")
        y = self.section(y + 20, "Super Mario 3D World")
        y = self.row(y, "Play", "Start" if ok else "Set up first", self.play, "Saves the connection and starts the game.",
                     hot=True, enabled=ok)
        self.row(y, "Super3D's own launcher", "Open", lambda: self.open("Super3D-launcher.exe"),
                 "Super3D's settings, mods and cheats. Playing from there has Archipelago too.", enabled=ok)

    def page_setup(self, ok):
        y = self.section(144, "Folders")
        y = self.row(y, "Super3D", self.cfg["folder"], lambda: self.choose("folder"),
                     "Where Super3D goes, or the Super3D folder you already have.\n\nOne you have must be version "
                     f"{L.S3D_VERSION}. Its original programs are kept beside the new ones, and your save stays.")
        y = self.row(y, "Game dump", self.cfg["dump"] or "Choose", lambda: self.choose("dump"),
                     "Your own copy of Super Mario 3D World + Bowser's Fury, version 1.2.2, as extracted folders.\n\nPick the "
                     "folder that holds exefs and romfs.")
        y = self.row(y, "Archipelago", self.cfg["archipelago"] or "Choose (optional)", lambda: self.choose("archipelago"),
                     "Where Archipelago is installed, so the game's world can be put in.\n\nOnly needed on the PC that makes "
                     "YAMLs and seeds.")
        y = self.section(y + 14, "Steps")
        for _, name, state, value in self.st:
            self.c.create_oval(X2 + 4, y + 6, X2 + 14, y + 16, fill=COLOURS[state], outline="")
            self.text(X2 + 26, y + 11, name, "small")
            t = self.text(X2 + 170, y, value, "small", DIM, "nw", X3 - X2 - 170)
            y = max(y + 28, self.c.bbox(t)[3] + 6)
        todo = any(s[2] == "todo" for s in self.st)
        can = todo and not self.checking and not any(s[2] == "bad" for s in self.st)
        label = "Checking" if self.checking else "Set up" if todo else "Everything is set up"
        self.row(H - 88, label, "Start" if can else "", self.set_up, "What's already done is skipped.", hot=True, enabled=can)

    def page_options(self, ok):
        have = bool(L.folder_version(self.cfg))
        y = self.section(144, "Super3D")
        y = self.row(y, "Open its folder", "", lambda: os.startfile(self.cfg["folder"]),
                     "Super3D's folder. Your save is in it: data\\user\\save\\GameData.bin", enabled=have)
        idle = have and not self.checking
        y = self.row(y, "Repair", "A few minutes", lambda: self.redo("repair"),
                     "For when the game won't start, or a Super3D update took Archipelago out.\n\nDownloads Super3D "
                     f"{L.S3D_VERSION} again, replaces all of its program files, puts the Archipelago build back, and builds "
                     "what's missing of the game.\n\nYour save and settings stay.", enabled=idle)
        y = self.row(y, "Reinstall", "About 20 minutes", lambda: self.redo("reinstall"),
                     "For when Repair didn't help.\n\nRepair, and everything made from your game dump is built again from "
                     "the start.\n\nYour save, settings and mods stay.", enabled=idle)
        y = self.row(y, "Restore the original Super3D", "", self.restore,
                     "Puts Super3D's own programs, updater and title screen back. Your save and game files stay.\n\nIts "
                     "launcher will then ask to rebuild the game code.", enabled=have)
        y = self.section(y + 20, "About")
        y = self.row(y, "This project on GitHub", "Open", lambda: webbrowser.open(f"https://github.com/{L.REPO}"),
                     "The guide, the options, and where to report a problem.")
        self.row(y, "Version", f"{L.VERSION}  ·  Super3D {L.S3D_VERSION}",
                 help_text="Super3D is by vfjoo888. This launcher and the Archipelago build aren't made or endorsed by its "
                           "author, nor by Nintendo.")

    def page_progress(self):
        self.say("The game is built from your files, once. You can use the PC meanwhile.\n\nIf you cancel, what's finished is "
                 "kept, and Set up carries on from there.")
        self.box(X2, 130, X3, 330, CARD, LINE, r=14)
        self.title_text((X2 + X3) / 2, 176, "Setting up your game", "center")
        self.box(X2 + 36, 220, X3 - 36, 234, LINE, r=7)
        self.draw_progress()
        self.row(350, "Cancel", "", self.job.cancel, "Stop the setup. What it finished is kept.", hot=True)

    def draw_progress(self):
        self.c.delete("progress")
        w = int((X3 - X2 - 72) * min(1.0, self.progress))
        if w > 2:
            self.c.create_rectangle(X2 + 36, 221, X2 + 36 + w, 233, fill=ACCENT, outline="", tags="progress")
        secs, mid = int(time.time() - self.started), (X2 + X3) / 2
        self.text(mid, 264, self.what, "small", DIM, "center", X3 - X2 - 40, tag="progress")
        self.text(mid, 296, f"{self.progress * 100:.0f}%   {secs // 60}:{secs % 60:02d}", "small", OFF, "center",
                  tag="progress")

    # ---- actions ----
    def choose(self, key):
        start = self.cfg[key]
        while start and not os.path.isdir(start) and os.path.dirname(start) != start:
            start = os.path.dirname(start)
        picked = filedialog.askdirectory(parent=self, initialdir=start or None, mustexist=True)
        if not picked:
            return
        self.cfg[key] = L.pick_folder(picked) if key == "folder" else os.path.normpath(picked)
        if key == "folder":
            server, slot = L.read_connection(self.cfg)
            self.server.set(server)
            self.slot.set(slot)
        L.save_config(self.cfg)
        self.refresh()

    def play(self):
        L.write_connection(self.cfg, self.server.get(), self.slot.get())
        self.open("Super3D.exe")

    def open(self, name):
        try:
            L.start(self.cfg, name)
        except OSError as e:
            messagebox.showerror("Couldn't start Super3D", str(e), parent=self)

    def redo(self, how):
        ver = L.folder_version(self.cfg)
        swap = f"\n\nSuper3D {ver} there is replaced by {L.S3D_VERSION}." if ver not in ("", "unknown", L.S3D_VERSION) else ""
        if messagebox.askyesno(how.capitalize(), f"{how.capitalize()} Super3D in this folder?\n\n{self.cfg['folder']}{swap}"
                               "\n\nYour save and settings stay.", parent=self):
            self.set_up(how)

    def restore(self):
        if not messagebox.askyesno("Restore Super3D", "Take the Archipelago build out and put Super3D's original programs "
                                   "back?", parent=self):
            return
        try:
            L.restore(self.cfg)
            self.help = "Super3D is as it was."
        except (L.SetupError, OSError) as e:
            self.help = str(e)
        self.refresh()

    def quit_app(self):
        if self.job:
            if not messagebox.askyesno("Setting up", "Stop the setup and close?", parent=self):
                return
            self.job.cancel()
        self.destroy()
