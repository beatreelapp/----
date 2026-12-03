"""Private Kaggle movie worker. Configuration and Blender script are prefixed at submission."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

def main():
    out = Path("/kaggle/working")
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        if MODEL_URL:
            model = work/"robin.blend"
            subprocess.run(["curl","-fsSL","--retry","3",MODEL_URL,"-o",str(model)],check=True)
        else:
            models = list(Path("/kaggle/input").rglob("Robin_Cherry_Soft_Hair.blend"))
            if len(models) != 1:
                raise RuntimeError("Expected one Robin_Cherry_Soft_Hair.blend in the attached dataset")
            model = models[0]
        if hashlib.sha256(model.read_bytes()).hexdigest() != MODEL_SHA:
            raise RuntimeError("Robin model checksum mismatch")
        url = "https://download.blender.org/release/Blender4.3/blender-4.3.2-linux-x64.tar.xz"
        subprocess.run(["curl","-fsSL","--retry","3",url,"-o","blender.tar.xz"],cwd=temp,check=True)
        subprocess.run(["tar","-xf","blender.tar.xz"],cwd=temp,check=True)
        script = work/"animate.py"
        script.write_text(ANIMATION)
        subprocess.run([str(work/"blender-4.3.2-linux-x64/blender"),"-b","--disable-autoexec",str(model),"--python-exit-code","1","-P",str(script),"--",str(out/"robin.mp4"),QUALITY],env={**os.environ,"ROBIN_GPU":"1"},check=True)
        if not (out/"robin.mp4").stat().st_size:
            raise RuntimeError("Empty video")
        (out/"receipt.json").write_text(json.dumps({"run":RUN}))
main()
