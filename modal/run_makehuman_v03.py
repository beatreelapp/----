"""Build real connected human base from official CC0 MakeHuman OBJ on Modal CPU."""
import io,os,subprocess,zipfile
import modal
app=modal.App("robin-assembled-human-base-v03")
image=(modal.Image.debian_slim(python_version="3.11")
  .apt_install("blender","python3-numpy","ca-certificates","libegl1","libgl1","libx11-6","libxrender1","libxkbcommon0","libsm6")
  .add_local_file("modal/build_makehuman_v03.py","/root/build_makehuman_v03.py")
  .add_local_file("assets/makehuman_base.obj","/root/makehuman_base.obj"))
OUTPUT=["human_body_base_v03.blend","human_body_base_v03.glb","body_report_v03.json",
        "body_front.png","body_side.png","body_back.png"]
@app.function(image=image,cpu=1,memory=4096,timeout=400)
def build():
    out="/tmp/makehuman_v03";os.makedirs(out,exist_ok=True)
    p=subprocess.run(["blender","--background","--factory-startup","--python","/root/build_makehuman_v03.py"],
      capture_output=True,text=True,timeout=350,env={**os.environ,"ROBIN_OUTPUT_DIR":out})
    if p.returncode or "MAKEHUMAN_CONNECTED_BASE_OK" not in p.stdout:
        raise RuntimeError((p.stdout+"\n"+p.stderr)[-4500:])
    zipbuf=io.BytesIO()
    with zipfile.ZipFile(zipbuf,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for n in OUTPUT:
            f=os.path.join(out,n)
            if not os.path.exists(f):raise RuntimeError("Missing asset "+n)
            z.write(f,arcname=n)
    return zipbuf.getvalue()
@app.local_entrypoint()
def main():
    data=build.remote()
    os.makedirs("makehuman_v03_output",exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for n in OUTPUT:
            with open(os.path.join("makehuman_v03_output",n),"wb") as f:f.write(z.read(n))
    print("MAKEHUMAN_V03_SAVED")
