"""Builds dist/SM3DW.AP.Launcher.exe: the launcher with the Archipelago build of Super3D, the apworld and the title tool.
No game files go in.

    python launcher/build_launcher.py <Super3D source, with the patch built in build/ap>
Needs PyInstaller, Pillow and oead.
"""
import os
import re
import shutil
import sys
import zipfile

import PyInstaller.__main__
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PAYLOAD = os.path.join(HERE, "payload")


def checked_apworld():
    """sm3dw.apworld, which must be packed from what worlds/sm3dw is now"""
    path = os.path.join(ROOT, "sm3dw.apworld")
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            with open(os.path.join(ROOT, "worlds", n), "rb") as f:
                assert z.read(n).replace(b"\r\n", b"\n") == f.read().replace(b"\r\n", b"\n"), f"{n}: pack the apworld again"
    return path


def main():
    src = os.path.abspath(sys.argv[1])
    exe = os.path.join(src, "build", "ap", "super3d.exe")
    with open(exe, "rb") as f:
        assert not re.search(rb"(?i)[a-z]:[\\/]users[\\/]", f.read()), "the program names a folder of this PC"
    fonts = os.path.join(src, "third_party", "fonts", "Nunito")
    for p, name in ((exe, "Super3D.exe"), (os.path.join(src, "recomp", "emit.py"), "emit.py"),
                    (checked_apworld(), "sm3dw.apworld"), (os.path.join(src, "LICENSE"), "Super3D-LICENSE.txt"),
                    (os.path.join(src, "THIRD_PARTY_NOTICES.md"), "THIRD_PARTY_NOTICES.md"),
                    (os.path.join(fonts, "OFL.txt"), "Nunito-OFL.txt"),
                    (os.path.join(fonts, "Nunito-SemiBold.ttf"), "Nunito-SemiBold.ttf"),
                    (os.path.join(fonts, "Nunito-ExtraBold.ttf"), "Nunito-ExtraBold.ttf")):
        shutil.copy2(p, os.path.join(PAYLOAD, name))
    Image.open(os.path.join(PAYLOAD, "archipelago.png")).convert("RGBA").save(
        os.path.join(PAYLOAD, "launcher.ico"), sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
    PyInstaller.__main__.run([
        os.path.join(HERE, "launcher.py"), "--name", "SM3DW.AP.Launcher", "--onefile", "--windowed", "--noconfirm",
        "--icon", os.path.join(PAYLOAD, "launcher.ico"), "--paths", HERE, "--hidden-import", "ui",
        "--add-data", f"{PAYLOAD}{os.pathsep}launcher/payload",
        "--add-data", f"{os.path.join(ROOT, 'tools', 'ap_title_mod.py')}{os.pathsep}tools",
        "--add-data", f"{os.path.join(ROOT, 'tools', 'fonts')}{os.pathsep}tools/fonts",
        "--collect-all", "oead",
        "--distpath", os.path.join(ROOT, "dist"), "--workpath", os.path.join(ROOT, "build"),
        "--specpath", os.path.join(ROOT, "build")])


if __name__ == "__main__":
    main()
