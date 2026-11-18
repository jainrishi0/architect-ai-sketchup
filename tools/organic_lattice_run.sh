#!/usr/bin/env bash
# One command: the terracotta lattice chandelier from a photo that has its SAM mask (WORKDIR/sam/chandelier.png) and MoGe
# depth (WORKDIR/moge/moge.npz). Hidden SketchUp and windowless Blender only. usage: bash tools/organic_lattice_run.sh WORKDIR
set -e
W="${1:-A:/SKETCHUP/FurniMaker/review/chandelier_terracotta}"
T="$(cd "$(dirname "$0")" && pwd)"
export OL_TEX="$W/work/clay.png" OL_DIR="$W" OL_PKG="$W/work/pkg.json"
python "$T/organic_lattice_build.py" 0.0098 "$W" 1.0 1529.2 13          # MoGe scale (1.74 m)
rm -f "$W/build_result.json"; export OL_NAME="${OL_STEM:-terracotta_chandelier}" OL_SKP="${OL_LIBRARY_SKP:-}"
powershell -NoProfile -File "A:/SKETCHUP/FurniMaker/review/run_wait.ps1" -script "$T/organic_lattice_skp.rb" -done "$W/build_result.json" -minutes 12
BL="$(ls -d "/c/Program Files/Blender Foundation/Blender "*/ | tail -1)"
"${BL}blender.exe" -b --factory-startup --python "$T/organic_lattice_blender.py" -- "$W/work/pkg.json" "$W/work/clay.png" "$W/blender_render.png" 128
python "$T/organic_lattice_measure.py" "$W" "$W/blender_render.png"
python "$T/organic_lattice_sbs.py" "$W" "${OL_STEM:-terracotta_chandelier}"
python "$T/organic_lattice_build.py" 0.0098 "$W" 1.37 1529.2 13          # the 2.4 m long variant
rm -f "$W/build_result.json"; export OL_NAME="${OL_STEM:-terracotta_chandelier}_2400" OL_SKP=""
powershell -NoProfile -File "A:/SKETCHUP/FurniMaker/review/run_wait.ps1" -script "$T/organic_lattice_skp.rb" -done "$W/build_result.json" -minutes 12
