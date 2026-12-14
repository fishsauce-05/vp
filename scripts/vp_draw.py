#!/usr/bin/env python
"""Draw diagram descriptions with Visual Paradigm: one .vpp project and one PNG per description.

usage: vp_draw.py OUT_DIR SPEC.txt [SPEC.txt ...]
"""
import glob
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_ID = "vpskill.draw"


def find_vp() -> str:
    found = sorted(glob.glob(r"C:\Program Files\Visual Paradigm*\scripts\Plugin.bat"))
    if not found:
        sys.exit("Visual Paradigm was not found under C:\\Program Files")
    return os.path.dirname(os.path.dirname(found[-1]))


def install_plugin(vp: str) -> None:
    """Compile the plugin and copy it into the user's VP plugin folder."""
    src = os.path.join(HERE, "plugin")
    target = os.path.join(os.environ["APPDATA"], "VisualParadigm", "plugins", PLUGIN_ID)
    classes = os.path.join(target, "classes")
    shutil.rmtree(target, ignore_errors=True)
    os.makedirs(classes)
    shutil.copy(os.path.join(src, "plugin.xml"), target)
    sources = [os.path.join(dp, f) for dp, _, fs in os.walk(os.path.join(src, "src")) for f in fs if f.endswith(".java")]
    # the runtime inside VP cannot read jar files with javac, so a JDK 11 or newer is needed
    javac = shutil.which("javac")
    if javac is None:
        sys.exit("A JDK (javac) is needed to build the plugin")
    subprocess.run([javac, "--release", "11", "-nowarn", "-encoding", "UTF-8",
                    "-cp", os.path.join(vp, "lib", "openapi.jar"), "-d", classes, *sources], check=True)


def run_bat(vp: str, line: str, timeout: int = 300) -> str:
    """The VP scripts must start in their own folder, and need a .cmd wrapper to survive the spaces."""
    fd, path = tempfile.mkstemp(suffix=".cmd")
    with os.fdopen(fd, "w", encoding="ascii") as f:
        f.write(f'@echo off\ncd /d "{os.path.join(vp, "scripts")}"\ncall .\\{line}\n')
    try:
        done = subprocess.run(["cmd", "/c", path], capture_output=True, text=True, errors="replace", timeout=timeout)
        return done.stdout + done.stderr
    finally:
        os.remove(path)


def posix(p: str) -> str:
    p = os.path.abspath(p).replace("\\", "/")
    if " " in p:
        sys.exit(f"VP's command line cannot take a path with spaces: {p}")
    return p


def draw(vp: str, spec: str, out_dir: str, base: str) -> dict:
    name = os.path.splitext(os.path.basename(spec))[0]
    vpp, log = posix(os.path.join(out_dir, name + ".vpp")), posix(os.path.join(out_dir, name + ".log"))
    if os.path.exists(vpp):
        os.remove(vpp)
    output = run_bat(vp, f'Plugin.bat -project {posix(base)} -upgrade-project -pluginid {PLUGIN_ID} '
                         f'-pluginargs "{posix(spec)} {vpp} {log}"')
    text = open(log, encoding="utf-8").read() if os.path.exists(log) else ""
    if "DONE" not in text:
        return {"spec": name, "ok": False, "log": text or output[-1500:]}
    img_dir = posix(os.path.join(out_dir, "img", name))
    shutil.rmtree(img_dir, ignore_errors=True)
    run_bat(vp, f'ExportDiagramImage.bat -project {vpp} -out {img_dir} -diagram "*" -type png_with_background')
    pictures = glob.glob(os.path.join(img_dir, "*.png"))
    png = None
    if pictures:
        png = os.path.join(out_dir, "img", name + ".png")
        shutil.move(pictures[0], png)
    shutil.rmtree(img_dir, ignore_errors=True)
    os.remove(log)
    for leftover in glob.glob(vpp + ".bak*"):
        os.remove(leftover)
    return {"spec": name, "ok": png is not None, "log": text.replace("DONE", "").strip(), "png": png, "vpp": vpp}


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    out_dir, specs = sys.argv[1], sys.argv[2:]
    os.makedirs(os.path.join(out_dir, "img"), exist_ok=True)
    vp = find_vp()
    install_plugin(vp)
    with tempfile.TemporaryDirectory(prefix="vpbase") as tmp:
        failed = 0
        for spec in specs:
            base = os.path.join(tmp, "base.vpp")
            shutil.copy(os.path.join(vp, "resources", "BaggageSchemas.vpp"), base)
            result = draw(vp, spec, out_dir, base)
            failed += not result["ok"]
            print(result)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
