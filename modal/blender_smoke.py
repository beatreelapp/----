"""Robin Studio: tiny, one-shot Blender smoke test in Modal.

No persistent service, no GPU, no user model, no background jobs.
Only checks that Blender launches in headless mode.
"""
import subprocess

import modal

app = modal.App("robin-blender-smoke-test")
image = modal.Image.debian_slim(python_version="3.11").apt_install("blender")


@app.function(image=image, cpu=1, memory=2048, timeout=120)
def check_blender() -> str:
    result = subprocess.run(
        ["blender", "--background", "--factory-startup", "--python-expr",
         "import bpy; print('ROBIN_BLENDER_OK', bpy.app.version_string)"],
        text=True, capture_output=True, timeout=90, check=True
    )
    output = result.stdout + result.stderr
    for line in output.splitlines():
        if line.startswith("ROBIN_BLENDER_OK"):
            return line
    raise RuntimeError("Blender started but confirmation marker was not found")


@app.local_entrypoint()
def main():
    print(check_blender.remote())
