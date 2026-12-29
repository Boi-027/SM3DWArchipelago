"""python launcher/test_launcher.py   (the payload must be there: build_launcher.py)"""
import io
import os
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import launcher as L


def put(path, data=b""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def fails(call, text):
    try:
        call()
    except L.SetupError as e:
        assert text in str(e), e
    else:
        raise AssertionError(f"no error: {text}")


def nso(build_id):
    return b"NSO0" + bytes(0x3C) + bytes.fromhex(build_id) + bytes(0x20)


with tempfile.TemporaryDirectory() as t:
    # the dump: nested folders, the exefs folder itself picked, another version, an incomplete romfs
    dump = os.path.join(t, "dump")
    put(f"{dump}/game/exefs/main", nso(L.GAME_BUILD_ID))
    put(f"{dump}/game/romfs/LayoutData/TitleLogo.szs")
    assert L.dump_problem(dump) == L.dump_problem(f"{dump}/game/exefs") == ""
    assert L.dump_problem("") and L.dump_problem(t + "/none")
    put(f"{t}/old/exefs/main", nso("9F7EFC2FB9653E5CDE03030478F23EDA7D18EF44"))
    put(f"{t}/old/romfs/LayoutData/TitleLogo.szs")
    assert "1.2.2" in L.dump_problem(t + "/old")
    put(f"{t}/part/exefs/main", nso(L.GAME_BUILD_ID))
    os.makedirs(f"{t}/part/romfs")
    assert "incomplete" in L.dump_problem(t + "/part")
    # a folder with other things in it is never filled directly
    assert L.pick_folder(dump) == os.path.join(os.path.normpath(dump), "Super3D")

    # another Super3D version is left alone
    cfg = {"folder": f"{t}/s8", "dump": dump, "archipelago": ""}
    put(f"{t}/s8/Super3D.exe", b"stock")
    put(f"{t}/s8/VERSION", b"0.8.0\n")
    fails(L.Setup(cfg, print).run, "0.8.0")
    assert open(f"{t}/s8/Super3D.exe", "rb").read() == b"stock"

    # a download that isn't the expected file is not used
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("Super3D/Super3D.exe", "bad")
    put(f"{t}/bad.zip", z.getvalue())
    L.S3D_URL = "file:///" + f"{t}/bad.zip".replace("\\", "/")
    cfg = dict(cfg, folder=f"{t}/new")
    fails(lambda: L.Setup(cfg, print).do_super3d(lambda *a: None), "checksum")
    assert os.listdir(cfg["folder"]) == []

    # the build goes in and comes out again: programs, recompiler and updater as they were
    s = f"{t}/s7"
    cfg = dict(cfg, folder=s)
    stock = {"Super3D.exe": b"a", "Super3D-launcher.exe": b"b", "game-build/recomp/emit.py": b"c",
             "update.ini": b"# x\nrepo=vfjoo888/Super3D\npubkey=\n", "data/user/save/GameData.bin": b"save"}
    for n, d in stock.items():
        put(f"{s}/{n}", d)
    for _ in range(2):  # (twice: the kept originals stay the originals)
        L.Setup(cfg, print).do_build(lambda *a: None)
    assert L.build_installed(cfg)
    L.restore(cfg)
    assert not L.build_installed(cfg)
    for n, d in stock.items():
        assert open(f"{s}/{n}", "rb").read() == d, n
    fails(lambda: L.restore(cfg), "nothing was changed")

    # repair over another version: its files and kept originals go, the save, settings and mods stay
    def release(name):
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w") as f:
            for n, d in (("VERSION", L.S3D_VERSION + "\n"), ("Super3D.exe", "new a"), ("Super3D-launcher.exe", "new b"),
                         ("game-build/recomp/emit.py", "new c"), ("update.ini", "repo=x\n")):
                f.writestr("Super3D/" + n, d)
        put(f"{t}/{name}", z.getvalue())
        L.S3D_URL, L.S3D_SHA = "file:///" + f"{t}/{name}".replace("\\", "/"), L.sha256(f"{t}/{name}")

    keep = {"data/user/save/GameData.bin": b"save", "data/pc-settings.ini": b"set", "data/mods/Mine/x": b"mod"}
    made = ("data/setup-state.txt", "data/game/super3d_game.dll", "data/spirv/a", "data/extract/romfs/a")

    def newer():
        for n, d in {**keep, **dict.fromkeys(made, b"old"), "VERSION": b"0.8.0\n", "Super3D.exe": b"8", "Super3D-launcher.exe": b"8",
                     "Super3D.original.exe": b"7", "Super3D-launcher.original.exe": b"7", "game-build/emit.original.py": b"7",
                     "game-build/recomp/emit.py": b"8", "game-build/recomp/extra.py": b"8"}.items():
            put(f"{s}/{n}", d)

    def read(n):
        with open(f"{s}/{n}", "rb") as f:
            return f.read()

    L.Setup.do_title = lambda self, say: None
    L._run_setup = lambda *a: subprocess.Popen(
        [sys.executable, "-c", "print('progress 1 x')"], stdout=subprocess.PIPE, text=True)
    release("good.zip")
    for how in ("repair", "reinstall"):
        newer()
        fails(L.Setup(cfg, lambda *a: None).run, "0.8.0")  # (Set up alone leaves another version be)
        assert read("Super3D.exe") == b"8"
        L.Setup(cfg, lambda *a: None, how).run()
        assert L.folder_version(cfg) == L.S3D_VERSION and L.build_installed(cfg)
        assert not os.path.exists(f"{s}/game-build/recomp/extra.py") and not os.path.exists(f"{s}/game-build.old")
        assert all(read(n) == d for n, d in keep.items())
        assert [os.path.exists(f"{s}/{n}") for n in made] == [how == "repair"] * len(made)
        L.restore(cfg)
        assert read("Super3D.exe") == b"new a" and read("game-build/recomp/emit.py") == b"new c"
    # a bad download, or a file in use, changes nothing
    newer()
    good, L.S3D_SHA = L.S3D_SHA, "0"
    fails(L.Setup(cfg, lambda *a: None, "reinstall").run, "checksum")
    L.S3D_SHA = good
    with open(f"{s}/game-build/recomp/extra.py", "rb"):
        fails(L.Setup(cfg, lambda *a: None, "repair").run, "Couldn't")
    assert read("VERSION") == b"0.8.0\n" and read("Super3D.exe") == b"8" and read("Super3D.original.exe") == b"7"
    assert all(os.path.exists(f"{s}/{n}") for n in made)
    # a linked dump is unlinked, not deleted; a dump kept inside data/extract stops it
    L.shutil.rmtree(f"{s}/data/extract/romfs")
    subprocess.run(["cmd", "/c", "mklink", "/J", os.path.normpath(f"{s}/data/extract/romfs"),
                    os.path.normpath(f"{dump}/game/romfs")], check=True, stdout=subprocess.DEVNULL)
    L.clear_game(cfg)
    assert not os.path.exists(f"{s}/data/extract/romfs") and L.dump_problem(dump) == ""
    put(f"{s}/data/extract/exefs/main", nso(L.GAME_BUILD_ID))
    put(f"{s}/data/extract/romfs/LayoutData/TitleLogo.szs")
    fails(L.Setup(dict(cfg, dump=f"{s}/data/extract"), lambda *a: None, "reinstall").run, "Move it out")

    L.write_connection(cfg, " archipelago.gg:1\n", "Boi SM3DW")
    assert L.read_connection(cfg) == ("archipelago.gg:1", "Boi SM3DW")
# a folder Super3D can't run from is refused before anything is put there
with tempfile.TemporaryDirectory() as t:
    cfg = {"folder": f"{t}/Spiele \u00e9/S3D", "dump": "", "archipelago": ""}
    assert L.status(cfg)[0][2] == "bad" and not L.ready(L.status(cfg))
    for how in ("", "repair"):
        fails(L.Setup(cfg, lambda *a: None, how).run, "accented")
    assert not os.path.exists(cfg["folder"])
print("ok")
