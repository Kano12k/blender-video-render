
    pivot.rotation_euler = (0, 0, 0)
    pivot.keyframe_insert(data_path="rotation_euler", frame=1)
    pivot.rotation_euler = (0, 0, math.radians(180))
    pivot.keyframe_insert(data_path="rotation_euler", frame=total_frames)
