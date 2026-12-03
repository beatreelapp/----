import json
import os
from pathlib import Path
import subprocess
import time

MODEL_DIGEST = "094f0ccf8ac58f0e4e1bffc3b5bf533ece46bc141beb606cdfd023631f063365"

def render(quality, status):
    folder = Path(os.environ["RUNNER_TEMP"])/"robin-wave"
    folder.mkdir(exist_ok=True)
    metadata = json.loads(Path("kaggle/blender/kernel-metadata.json").read_text())
    owner = metadata["id"].split("/")[0]
    run = os.environ["GITHUB_RUN_ID"]+"-"+os.environ["GITHUB_RUN_ATTEMPT"]
    metadata.update(id=owner+"/robin-wave-"+run,title="Robin Wave "+run)
    model_url = "https://raw.githubusercontent.com/beatreelapp/----/92ae08e2456ebeb4a6d4f1129e521f2689be2c7a/Robin_Cherry_Soft_Hair.blend"
    (folder/"kernel-metadata.json").write_text(json.dumps(metadata))
    config = dict(MODEL_URL=model_url, MODEL_SHA=MODEL_DIGEST, RUN=run, QUALITY=quality,
                  ANIMATION=Path("kaggle/wave/animate.py").read_text())
    program = "".join(f"{key} = {value!r}\n" for key,value in config.items())
    (folder/"run.py").write_text(program+Path("kaggle/wave/kernel.py").read_text())
    status("إرسال مشهد روبن إلى Kaggle")
    subprocess.run(["kaggle","kernels","push","-p",str(folder)],check=True,timeout=100)
    output = folder/"output"
    deadline = time.monotonic() + (55 if quality=="preview" else 300)*60
    while time.monotonic()<deadline:
        state = subprocess.run(["kaggle","kernels","status",metadata["id"]],capture_output=True,text=True,timeout=45)
        if state.returncode==0:
            value = state.stdout.upper()
            if "ERROR" in value or "CANCEL" in value:
                subprocess.run(["kaggle","kernels","logs",metadata["id"]],timeout=45)
                raise RuntimeError("Kaggle render failed")
            if "COMPLETE" in value:
                result = subprocess.run(["kaggle","kernels","output",metadata["id"],"-p",str(output),"-o"],timeout=120)
                receipt = output/"receipt.json"
                if result.returncode==0 and receipt.exists() and json.loads(receipt.read_text()).get("run")==run:
                    video=output/"robin.mp4"
                    if video.is_file() and video.stat().st_size:
                        return video
        time.sleep(20)
    raise RuntimeError("Kaggle render timed out")
