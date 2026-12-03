"""Animate the validated MPFB rig. Run with Blender --python ... -- output.mp4 preview|full."""
import math
import sys
import bpy
from mathutils import Quaternion, Vector

output, quality = sys.argv[sys.argv.index("--") + 1:]
scene = bpy.context.scene
rig = bpy.data.objects["Human.rig"]
bones = rig.pose.bones
scene.render.fps = 24
scene.frame_start = 1
scene.frame_end = 48 if quality == "preview" else 192
# Key poses use armature-space directions so MPFB bone roll is respected.
def aim(name, direction, amount, frame):
    bone = bones[name]
    basis = bone.parent.matrix @ bone.parent.bone.matrix_local.inverted() @ bone.bone.matrix_local
    desired = basis.to_3x3().inverted() @ Vector(direction)
    turn = Vector((0, 1, 0)).rotation_difference(desired.normalized())
    bone.rotation_mode = "QUATERNION"
    bone.rotation_quaternion = Quaternion().slerp(turn, amount)
    bone.keyframe_insert(data_path="rotation_quaternion", frame=frame)
    bpy.context.view_layer.update()

for t, lift, swing in [(0,0,0),(.23,1,-1),(.34,1,1),(.45,1,-1),(.56,1,1),(.68,1,-1),(.8,1,0),(1,0,0)]:
    frame = 1 + round(t * (scene.frame_end - 1))
    scene.frame_set(frame)
    aim("upperarm01.R", (-.65,-.48,-.44), lift, frame)
    aim("lowerarm01.R", (.16 + .17*swing,-.19,.97), lift, frame)
    aim("wrist.R", (-.13+.39*swing,-.1,.94), lift, frame)
    for side, sign in [("L",1),("R",-1)]:
        bone = bones["oris03."+side]
        delta = Vector((sign*.0035,-.0005,.0045))*lift
        bone.location = bone.bone.matrix_local.to_3x3().inverted() @ delta
        bone.keyframe_insert(data_path="location", frame=frame)

# Keep the posed front strap outside the shoulder during the greeting.
dress = bpy.data.objects["Robin | halter dress"]
strap = dress.vertex_groups.new(name="Wave shoulder clearance")
for vertex in dress.data.vertices:
    x,y,z = vertex.co
    if x < -.02 and z > 1.24:
        strap.add([vertex.index], min(1., (z-1.24)/.04), "REPLACE")
wrap = dress.modifiers.new("Posed shoulder clearance", "SHRINKWRAP")
wrap.target = bpy.data.objects["Robin | MPFB body"]
wrap.wrap_method = "NEAREST_SURFACEPOINT"
wrap.wrap_mode = "OUTSIDE"
wrap.offset = .003
wrap.vertex_group = strap.name
dress.modifiers.move(len(dress.modifiers)-1, 1)
scene.frame_set(1)
camera = scene.camera
focus = Vector((-.10,-.02,1.19))
camera.location = focus + Vector((0,-3,.03))
camera.rotation_euler = (focus-camera.location).to_track_quat("-Z","Y").to_euler()
camera.data.type = "ORTHO"
camera.data.ortho_scale = 1.50
scene.render.resolution_x, scene.render.resolution_y = (360,640) if quality=="preview" else (1080,1920)
scene.render.resolution_percentage = 100
scene.render.engine = "CYCLES"
scene.cycles.samples = 12 if quality=="preview" else 64
scene.cycles.use_denoising = True
scene.render.image_settings.file_format = "FFMPEG"
scene.render.ffmpeg.format = "MPEG4"
scene.render.ffmpeg.codec = "H264"
scene.render.ffmpeg.constant_rate_factor = "HIGH"
scene.render.filepath = output
scene.render.use_file_extension = True
import os
if os.getenv("ROBIN_GPU") == "1":
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX","CUDA"):
        try:
            prefs.compute_device_type = backend
            devices = prefs.get_devices_for_type(backend)
        except (RuntimeError,TypeError):
            continue
        selected = [d for d in devices if d.type == backend]
        if selected:
            for d in devices:
                d.use = d.type == backend
            scene.cycles.device = "GPU"
            print("Robin GPU:", backend, [d.name for d in selected], flush=True)
            break
    else:
        raise RuntimeError("No compatible Kaggle GPU")
bpy.ops.render.render(animation=True)
