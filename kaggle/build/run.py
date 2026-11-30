import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
from time import perf_counter


OUTPUT = Path("/kaggle/working")

# Reuse the existing dependency setup. Blender's background mode takes the
# place of the launcher; the timing entry point runs the same build script.
LAUNCH = """
xvfb-run() {
    local args=("${@:2}")
    if [[ $1 != -a || ${args[-2]} != --python || ${args[-1]} != team/build_mpfb_request.py ]]; then
        echo 'Unexpected Robin build launcher arguments' >&2
        return 1
    fi
    args[-1]=kaggle/build/blender_entry.py
    printf 'ROBIN: downloads and extraction: %s s\\n' "$SECONDS"
    "${args[@]}"
}
source team/run_mpfb_request.sh plan.json "$1"
"""


def main():
    (bundle,) = Path("/kaggle/input").rglob("robin-build.bin")
    with tempfile.TemporaryDirectory() as directory, (OUTPUT / "render.log").open("w") as log:
        start = perf_counter()
        work = Path(directory)
        source = work / "source"
        source.mkdir()
        with tarfile.open(bundle, "r:gz") as archive:
            archive.extractall(source, filter="data")
        run = (source / "github-run.txt").read_text().strip()
        print(f"GitHub run {run}", file=log)
        print(f"ROBIN: input extraction: {perf_counter() - start:.2f} s", file=log, flush=True)
        raw = work / "results"
        env = os.environ | {"ROBIN_GPU": "1", "ROBIN_FACE": (source / "face.json").read_text()}
        env.pop("DISPLAY", None)
        try:
            subprocess.run(
                ["bash", "-euo", "pipefail", "-c", LAUNCH, "robin-build", str(raw)],
                cwd=source, env=env, stdout=log, stderr=subprocess.STDOUT, check=True,
            )
            for name in (source / "kaggle/build/results.txt").read_text().splitlines():
                if (raw / name).is_file():
                    shutil.copy2(raw / name, OUTPUT / name)
            shutil.copy2(source / "face.json", OUTPUT / "face.json")
        finally:
            log.flush()
            # Surface recent Blender output if Kaggle marks the kernel as failed.
            for line in (OUTPUT / "render.log").read_text(errors="replace").splitlines()[-60:]:
                print(line, flush=True)


if __name__ == "__main__":
    main()
