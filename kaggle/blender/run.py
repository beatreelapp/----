import subprocess
import tempfile
from pathlib import Path


BLENDER_DIR = "blender-4.3.2-linux-x64"
ARCHIVE = f"{BLENDER_DIR}.tar.xz"
URL = f"https://download.blender.org/release/Blender4.3/{ARCHIVE}"
OUTPUT = Path("/kaggle/working")

# Kaggle uploads only the script named in kernel-metadata.json.
RENDER_SCRIPT = """\
import platform
import sys
from time import perf_counter

import bpy

backend, image_path = sys.argv[sys.argv.index("--") + 1:]
# Blender's factory startup scene has a cube, light, and camera.
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.render.resolution_x = 512
scene.render.resolution_y = 512
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.cycles.samples = 128
scene.cycles.use_adaptive_sampling = False
scene.cycles.use_denoising = False

if backend == "CPU":
    scene.cycles.device = "CPU"
    print(f"CPU device: {platform.processor() or platform.machine()}", flush=True)
else:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = backend
    devices = prefs.get_devices_for_type(backend)
    for device in devices:
        device.use = device.type == backend
    enabled = [device.name for device in devices if device.use]
    if not enabled:
        raise RuntimeError(f"No {backend} devices available")
    scene.cycles.device = "GPU"
    print(f"GPU devices ({backend}): {', '.join(enabled)}", flush=True)

start = perf_counter()
result = bpy.ops.render.render()
elapsed = perf_counter() - start
if "FINISHED" not in result:
    raise RuntimeError(f"{backend} render did not finish: {result}")
print(f"{backend} render time: {elapsed:.2f} s", flush=True)
if backend != "CPU":
    bpy.data.images["Render Result"].save_render(image_path, scene=scene)
"""


def main():
    # Keep the download and extracted Blender outside Kaggle's output directory.
    with tempfile.TemporaryDirectory() as directory, (OUTPUT / "render.log").open("w") as log:
        work = Path(directory)
        print(f"GitHub run {globals().get('GITHUB_RUN', 'local')}", file=log, flush=True)
        try:
            subprocess.run(
                ["curl", "-fsSL", "--retry", "3", URL, "-o", ARCHIVE],
                cwd=work, stdout=log, stderr=subprocess.STDOUT, check=True,
            )
            subprocess.run(
                ["tar", "-xJf", ARCHIVE],
                cwd=work, stdout=log, stderr=subprocess.STDOUT, check=True,
            )
            script = work / "render.py"
            script.write_text(RENDER_SCRIPT, encoding="utf-8")
            image = OUTPUT / "test.png"
            blender = [
                str(work / BLENDER_DIR / "blender"), "--background", "--factory-startup",
                "--python-exit-code", "1", "--python", str(script), "--",
            ]
            for backend in ("OPTIX", "CUDA"):
                try:
                    subprocess.run(
                        blender + [backend, str(image)],
                        stdout=log, stderr=subprocess.STDOUT, check=True,
                    )
                except subprocess.CalledProcessError:
                    if backend != "OPTIX":
                        raise
                    print("OptiX failed. Retrying with CUDA.", file=log, flush=True)
                else:
                    break
            if not image.is_file() or not image.stat().st_size:
                raise RuntimeError("Blender did not produce test.png")
            subprocess.run(
                blender + ["CPU", str(image)],
                stdout=log, stderr=subprocess.STDOUT, check=True,
            )
        finally:
            log.flush()
            print((OUTPUT / "render.log").read_text(encoding="utf-8", errors="replace"), flush=True)


if __name__ == "__main__":
    main()
