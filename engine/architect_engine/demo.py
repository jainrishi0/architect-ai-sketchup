"""Integrated demonstration room (approved bd6d44c layout, D1 detailing), built by the universal room pipeline.

The room itself is defined by presets.demo_master_bedroom; this module is only the engine entry point.
Options (merged over presets.DEMO_OPTIONS): walls_mm, wall_finish, partition, skirting, cornice, ceilings, detail,
materials, furniture, lod."""

from . import building, presets

SPEC = presets.DEMO_OPTIONS  # kept for callers that read the option defaults


def demo_room(data=None):
    spec, options = presets.demo_master_bedroom(data)
    r = building.build(spec)
    r["spec"] = options
    return r
