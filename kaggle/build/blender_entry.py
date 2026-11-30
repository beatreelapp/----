import runpy
import sys
from time import perf_counter

import bpy


def main():
    sys.stdout.reconfigure(line_buffering=True)
    render_seconds = 0.0
    render_start = 0.0
    render_count = 0

    def start_render(scene):
        nonlocal render_start
        render_start = perf_counter()

    def finish_render(scene):
        nonlocal render_seconds, render_count
        elapsed = perf_counter() - render_start
        render_seconds += elapsed
        render_count += 1
        print(f"ROBIN: {scene.render.engine} {scene.render.filepath}: {elapsed:.2f} s", flush=True)

    bpy.app.handlers.render_init.append(start_render)
    bpy.app.handlers.render_complete.append(finish_render)
    bpy.app.handlers.render_cancel.append(finish_render)
    start = perf_counter()
    try:
        runpy.run_path("team/build_mpfb_request.py", run_name="__main__")
    finally:
        total = perf_counter() - start
        print(f"ROBIN: build excluding renders: {total - render_seconds:.2f} s", flush=True)
        print(f"ROBIN: renders ({render_count}): {render_seconds:.2f} s", flush=True)
        print(f"ROBIN: Blender build and renders: {total:.2f} s", flush=True)


if __name__ == "__main__":
    main()
