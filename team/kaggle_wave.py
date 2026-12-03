import json
import os
from pathlib import Path
import subprocess
import time

MODEL_DIGEST = "69b27f06e03e0af1867843ce4789df0d4cb6012ceeda7600d6cef8482df27802"

def render(quality, status):
    folder = Path(os.environ["RUNNER_TEMP"])/"robin-wave"
    folder.mkdir(exist_ok=True)
    metadata = json.loads(Path("kaggle/blender/kernel-metadata.json").read_text())
    owner = metadata["id"].split("/")[0]
    run = os.environ["GITHUB_RUN_ID"]+"-"+os.environ["GITHUB_RUN_ATTEMPT"]
    metadata.update(id=owner+"/robin-wave-"+run,title="Robin Wave "+run)
    model_url = os.environ.get("ROBIN_WAVE_MODEL_URL","")
    if not model_url:
        metadata["dataset_sources"] = [owner+"/robin-wave-model"]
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
