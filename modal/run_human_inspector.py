"""Inspect the OFFICIAL CC0 Human Base Meshes in a transient Modal CPU job."""
import io
import os
import subprocess
import urllib.request
import zipfile
import modal
app=modal.App("robin-human-base-meshes-inspector")
bundle_url="https://download.blender.org/demo/asset-bundles/human-base-meshes/human-base-meshes-bundle-v1.4.1.zip"
image=(modal.Image.debian_slim(python_version="3.11")
       .apt_install("blender","python3-numpy","ca-certificates")
       .add_local_file("modal/inspect_human_bundle_blender.py","/root/inspect_human_bundle_blender.py"))
@app.function(image=image,cpu=1,memory=4096,timeout=480)
def inspect():
    base="/tmp/human_bundle";os.makedirs(base,exist_ok=True)
    zip_path=base+"/source.zip"
    urllib.request.urlretrieve(bundle_url,zip_path)
    with zipfile.ZipFile(zip_path) as z:
        names=[n for n in z.namelist() if n.endswith(".blend")]
        if len(names)!=1:raise RuntimeError("Unexpected source bundle contents")
        z.extract(names[0],base)
    dest="/tmp/human_audit";os.makedirs(dest,exist_ok=True)
    proc=subprocess.run(["blender","--background","--factory-startup","--python",
        "/root/inspect_human_bundle_blender.py"],text=True,capture_output=True,timeout=420,
        env={**os.environ,"ROBIN_ASSET_ROOT":base,"ROBIN_OUTPUT_DIR":dest})
    if proc.returncode or "HUMAN_ASSET_INSPECTION_OK" not in proc.stdout:
        raise RuntimeError("Asset inspection failed: "+(proc.stdout+"\n"+proc.stderr)[-4000:])
    archive=io.BytesIO()
    with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for filename in ("asset_inventory.json","female_base_inspection.png"):
            file=os.path.join(dest,filename)
            if os.path.isfile(file):z.write(file,arcname=filename)
    return archive.getvalue()
@app.local_entrypoint()
def main():
    result=inspect.remote();os.makedirs("inspection_output",exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(result)) as z:
        for n in ("asset_inventory.json","female_base_inspection.png"):
            if n in z.namelist():
                with open("inspection_output/"+n,"wb") as f:f.write(z.read(n))
    print("HUMAN_ASSET_INSPECTION_FINISHED")
