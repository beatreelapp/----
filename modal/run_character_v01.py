"""Modal execution for v0.1 BODY BLOCKOUT. Does not run a persistent server."""
import io
import os
import zipfile
import subprocess
import modal

app = modal.App("robin-second-character-v01")
image = (modal.Image.debian_slim(python_version="3.11")
    .apt_install("blender", "python3-numpy")
    .add_local_file("modal/build_character_v01.py", "/root/build_character_v01.py"))

@app.function(image=image, cpu=1, memory=4096, timeout=360)
def build_character():
    os.makedirs("/tmp/robin_build", exist_ok=True)
    p = subprocess.run(
        ["blender", "--background", "--factory-startup", "--python", "/root/build_character_v01.py"],
        capture_output=True, text=True, timeout=340,
        env={**os.environ, "ROBIN_OUTPUT_DIR":"/tmp/robin_build"}
    )
    if p.returncode != 0:
        raise RuntimeError("Blender build failed: " + (p.stdout + p.stderr)[-3000:])
    if "ROBIN_BUILD_OK" not in p.stdout:
        raise RuntimeError("Blender finished without confirmation: "+p.stdout[-2000:])
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in ("adult_character_blockout_v01.blend",
                     "adult_character_blockout_v01.glb", "audit.json"):
            filepath="/tmp/robin_build/"+name
            if not os.path.isfile(filepath):
                raise RuntimeError("Missing expected output: "+name)
            archive.write(filepath, arcname=name)
    return buf.getvalue()

@app.local_entrypoint()
def main():
    data=build_character.remote()
    os.makedirs("output", exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        # fixed expected names only (no untrusted paths)
        for name in ("adult_character_blockout_v01.blend",
                     "adult_character_blockout_v01.glb", "audit.json"):
            with open(os.path.join("output", name), "wb") as target:
                target.write(archive.read(name))
    print("CHARACTER_BLOCKOUT_READY output/ (Blender file, GLB, audit)")
