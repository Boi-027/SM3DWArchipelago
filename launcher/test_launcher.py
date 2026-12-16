"""python launcher/test_launcher.py   (the payload must be there: build_launcher.py)"""
import io
import os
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

    L.write_connection(cfg, " archipelago.gg:1\n", "Boi SM3DW")
    assert L.read_connection(cfg) == ("archipelago.gg:1", "Boi SM3DW")
print("ok")
