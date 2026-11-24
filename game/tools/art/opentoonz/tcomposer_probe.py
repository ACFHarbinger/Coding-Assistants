"""Run OpenToonz tcomposer headless (flatpak) on a scene, with the traps found in the trial handled.

Traps: (1) scene path MUST be absolute (relative path => infinite loop probing 'scenes.xml', 100% CPU);
(2) always wrap in a timeout; (3) flatpak needs --filesystem=<dir> for scenes outside $HOME.
Usage: tcomposer_probe.py /abs/path/scene.tnz [/abs/projects_dir]
"""
import os
import subprocess
import sys

scene = sys.argv[1]
assert os.path.isabs(scene), "tcomposer hangs on relative scene paths"
cmd = ["timeout", "60", "flatpak", "run", f"--filesystem={os.path.dirname(scene)}",
       "--command=tcomposer", "io.github.OpenToonz", scene]
if len(sys.argv) > 2:
    cmd += ["-TOONZPROJECTS", sys.argv[2]]
env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
r = subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)
print(r.stdout[-800:], r.stderr[-800:], "rc", r.returncode)
