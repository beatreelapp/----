"""One-shot CPU build from official CC0 Blender human-base-meshes v1.4.1."""
import io,os,subprocess,zipfile
import modal
app=modal.App("robin-character-official-base-v02")
image=(modal.Image.debian_slim(python_version="3.11")
       .apt_install("blender","python3-numpy","ca-certificates",
           "libegl1","libgl1","libx11-6","libxrender1","libxkbcommon0","libsm6")
       .add_local_file("modal/build_official_body_v02.py","/root/build_official_body_v02.py")
       .add_local_file("assets/human-base-meshes-bundle-v1.4.1.zip","/root/human-base-meshes-bundle-v1.4.1.zip"))
OUTPUTS=["body_report_v02.json","body_front.png","body_side.png","body_back.png",
         "character_base_v02.blend","character_base_v02.glb"]
@app.function(image=image,cpu=1,memory=4096,timeout=600)
def build():
    root="/tmp/human_bundle";os.makedirs(root,exist_ok=True)
    source="/root/human-base-meshes-bundle-v1.4.1.zip"
    with zipfile.ZipFile(source) as z:
        found=[n for n in z.namelist() if n.endswith("human_base_meshes_bundle.blend")]
        if len(found)!=1:raise RuntimeError("Expected one .blend in official bundle")
        z.extract(found[0],root)
        path=os.path.join(root,found[0])
    out="/tmp/character_v02";os.makedirs(out,exist_ok=True)
    p=subprocess.run(["blender","--background","--factory-startup","--python",
                      "/root/build_official_body_v02.py"],
                     capture_output=True,text=True,timeout=550,
                     env={**os.environ,"HUMAN_BUNDLE_BLEND":path,"ROBIN_OUTPUT_DIR":out})
    if p.returncode or "OFFICIAL_FEMALE_BASE_V02_OK" not in p.stdout:
        raise RuntimeError((p.stdout+"\n"+p.stderr)[-7000:])
    outzip=io.BytesIO()
    with zipfile.ZipFile(outzip,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for n in OUTPUTS:
            fp=os.path.join(out,n)
            if os.path.isfile(fp):z.write(fp,arcname=n)
    return outzip.getvalue()
@app.local_entrypoint()
def main():
    os.makedirs("official_body_v02_output",exist_ok=True)
    result=build.remote()
    with zipfile.ZipFile(io.BytesIO(result)) as z:
        for name in z.namelist():
            if name not in OUTPUTS:continue
            with open(os.path.join("official_body_v02_output",name),"wb") as f:f.write(z.read(name))
    print("OFFICIAL_FEMALE_BASE_V02_OUTPUT_READY")
