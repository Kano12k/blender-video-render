
import bpy
import math
import os
import sys

def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []

    chunk = 1
    samples = 32
    fps = 24
    for i, arg in enumerate(argv):
        if arg == "--chunk" and i + 1 < len(argv):
            chunk = int(argv[i + 1])
        elif arg == "--samples" and i + 1 < len(argv):
            samples = int(argv[i + 1])
        elif arg == "--fps" and i + 1 < len(argv):
            fps = int(argv[i + 1])
    return chunk, samples, fps


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_scene(total_frames: int, fps: int):
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = total_frames

    # Resolution: 720p 16:9
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100

    # Render Engine: Cycles CPU + OpenImageDenoise
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3

    # Dark moody world background
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.02, 0.03, 0.06, 1.0)
    bg.inputs[1].default_value = 0.6

    # Floor plane
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor_mat = bpy.data.materials.new("FloorMat")
    floor_mat.use_nodes = True
    bsdf = floor_mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.06, 0.07, 0.10, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.35
    floor.data.materials.append(floor_mat)

    # Hero object (stylized rotating beveled cube)
    bpy.ops.mesh.primitive_cube_add(size=1.8, location=(0, 0, 1.5))
    hero = bpy.context.active_object
    bevel = hero.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.12
    bevel.segments = 4
    bpy.ops.object.shade_smooth()

    hero_mat = bpy.data.materials.new("HeroMat")
    hero_mat.use_nodes = True
    h_bsdf = hero_mat.node_tree.nodes.get("Principled BSDF")
    h_bsdf.inputs["Base Color"].default_value = (0.95, 0.45, 0.15, 1.0)
    h_bsdf.inputs["Metallic"].default_value = 0.25
    h_bsdf.inputs["Roughness"].default_value = 0.2
    hero.data.materials.append(hero_mat)

    # Keyframe hero rotation and gentle bob across full 20 seconds
    for f in range(1, total_frames + 1, 12):
        t = (f - 1) / (total_frames - 1)
        hero.location.z = 1.5 + 0.25 * math.sin(t * math.pi * 4)
        hero.rotation_euler = (
            t * math.pi * 2,
            t * math.pi * 4,
            0.0,
        )
        hero.keyframe_insert(data_path="location", frame=f)
        hero.keyframe_insert(data_path="rotation_euler", frame=f)

    # Warm Key Light
    bpy.ops.object.light_add(type='AREA', location=(5, -5, 6))
    key = bpy.context.active_object
    key.data.energy = 600
    key.data.size = 3.0
    key.data.color = (1.0, 0.85, 0.7)
    key.rotation_euler = (math.radians(52), 0, math.radians(45))

    # Cool Rim Light
    bpy.ops.object.light_add(type='AREA', location=(-5, 4, 4))
    rim = bpy.context.active_object
    rim.data.energy = 450
    rim.data.size = 2.5
    rim.data.color = (0.4, 0.75, 1.0)
    rim.rotation_euler = (math.radians(65), 0, math.radians(-135))

    # Camera orbiting smoothly around hero
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 1.5))
    target = bpy.context.active_object

    bpy.ops.object.camera_add(location=(0, -6.5, 2.8))
    cam = bpy.context.active_object
    scene.camera = cam
    cam.data.lens = 45

    track = cam.constraints.new(type='TRACK_TO')
    track.target = target
    track.track_axis = 'TRACK_NEGATIVE_Z'
    track.up_axis = 'UP_Y'

    # Parent camera to rotating pivot for smooth 20s orbit
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0))
    pivot = bpy.context.active_object
    cam.parent = pivot

    pivot.rotation_euler = (0, 0, 0)
    pivot.keyframe_insert(data_path="rotation_euler", frame=1)
    pivot.rotation_euler = (0, 0, math.radians(180))
    pivot.keyframe_insert(data_path="rotation_euler", frame=total_frames)
    for fc in pivot.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'


def main():
    chunk, samples, fps = parse_args()
    total_seconds = 20
    chunk_seconds = 5
    total_frames = total_seconds * fps
    frames_per_chunk = chunk_seconds * fps

    start_frame = (chunk - 1) * frames_per_chunk + 1
    end_frame = chunk * frames_per_chunk

    clear_scene()
    build_scene(total_frames=total_frames, fps=fps)

    scene = bpy.context.scene
    scene.cycles.samples = samples
    scene.frame_start = start_frame
    scene.frame_end = end_frame

    out_dir = f"output/chunk_{chunk}"
    os.makedirs(out_dir, exist_ok=True)
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = os.path.join(out_dir, "frame_")

    print(f"Rendering chunk {chunk}: frames {start_frame}-{end_frame} at {samples} samples...")
    bpy.ops.render.render(animation=True)
    print(f"Finished chunk {chunk}.")


if __name__ == "__main__":
    main()
