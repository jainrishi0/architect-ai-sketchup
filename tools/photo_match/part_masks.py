"""Flat part-mask render for the office photo match (Blender only, Workbench, no lights).

Run:  blender -b --factory-startup -P part_masks.py -- cfg.json
cfg: {obj, eye_mm, fov, frame [w,h], out}. Writes out (PNG) with one flat colour per part on black,
and out.json with the part -> colour map. Parts come from OBJ object names (the names the Room Generator
gives each piece), so a mask is the model's own geometry, not a trace of the photo.
"""
import bpy, json, math, re, sys
from mathutils import Vector

cfg = json.load(open(sys.argv[sys.argv.index("--") + 1]))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=cfg["obj"], global_scale=0.0254, up_axis="Z", forward_axis="Y",
                      use_split_objects=True, use_split_groups=True)

# base names (digits stripped) -> part; the walls, floor, ceiling and lamps are not parts
SHELVING = {"Shelf", "Shelf_upright", "Shelf_rim", "Base_cabinet", "Diffuser", "Book_flat", "Book", "Vase", "Reel",
            "Reel_stand", "Clapperboard", "Clapper_stripes", "Plant"}
WALNUT = {"Walnut_panel", "Flute", "Fluted_base"}
STONE = {"Stone_panel", "Stone_joint", "Pier"}
WINDOW = {"Sill", "Mullion", "End_frame", "Transom", "Blind_slat", "Pelmet", "Sky", "Tower", "Canopy"}
BULKHEAD = {"Back_bulkhead", "Left_bulkhead", "AC_bulkhead", "AC_grille"}
NICHE = {"Niche", "Art_frame", "Art", "Art_figure"}
CHAIR = {"Base_arm", "Castor", "Gas_column", "Seat", "Back", "Head_pad", "Arm_stem", "Arm_pad", "Rail", "Seat_deck",
         "Seat_cushion", "Shell", "Lining", "Post", "Foot"}
DESK = {"Top", "Top_rim", "Pylon", "Drawer_box", "Pull", "Monitor", "Monitor_foot", "Monitor_stand", "Keyboard",
        "Mouse", "Notebook", "Magazine"}
CABINET = {"Cabinet", "Cabinet_top", "Low_cabinet"}
TABLE = {"Top", "Top_rim", "Leg", "Tray", "Decanter", "Stopper", "Tumbler", "Rim", "Lens"}
TABLE_AT = (4296.0, 3713.0)  # low table centre, world mm (room x 2528 + 1768)
RUG = {"Rug"}
PARTS = ["shelving", "walnut_panels", "stone", "window", "bulkheads", "niche_frame", "desk", "chairs", "low_table",
         "rug", "cabinet"]
COLOURS = {p: (i + 1) * 20 / 255.0 for i, p in enumerate(PARTS)}  # well-separated flat greys, read back by nearest value


def part_of(o):
    # OBJ import names: "Mesh12 <piece> <category> Room_Generator_office_ref Model"; the piece is the 2nd token
    toks = o.name.split()
    base = re.sub(r"\d+$", "", toks[1]) if len(toks) > 1 else ""
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    cx = sum(p.x for p in pts) / 8 * 1000
    cy = sum(p.y for p in pts) / 8 * 1000
    cz_top = max(p.z for p in pts) * 1000
    if base in TABLE and math.hypot(cx - TABLE_AT[0], cy - TABLE_AT[1]) < 700 and cz_top < 500:
        return "low_table"
    if base == "Top" and cz_top < 500:
        return "low_table"
    if base in SHELVING:
        return "shelving"
    if base in WALNUT:
        return "walnut_panels"
    if base in STONE:
        return "stone"
    if base in WINDOW:
        return "window"
    if base in BULKHEAD:
        return "bulkheads"
    if base in NICHE:
        return "niche_frame"
    if base in CHAIR:
        return "chairs"
    if base in DESK:
        return "desk"
    if base in CABINET:
        return "cabinet"
    if base in RUG:
        return "rug"
    return None


def emission_material(name, srgb):
    # pure emission: the render returns exactly the sRGB value, with no light, shading or view curve
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (lin(srgb), lin(srgb), lin(srgb), 1.0)
    em.inputs["Strength"].default_value = 1.0
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


counts = {}
for o in list(bpy.data.objects):
    if o.type != "MESH":
        continue
    p = part_of(o)
    if p is None:
        o.hide_render = True
        continue
    counts[p] = counts.get(p, 0) + 1
    o.data.materials.clear()
    o.data.materials.append(emission_material("PartMask " + p, COLOURS[p]))
    o.hide_render = False

sc = bpy.context.scene
sc.world = bpy.data.worlds.new("MaskWorld")
sc.world.use_nodes = True  # default world is grey (about sRGB 63), which would read as a part
for n in sc.world.node_tree.nodes:
    if n.type == "BACKGROUND":
        n.inputs[0].default_value = (0, 0, 0, 1)
        n.inputs[1].default_value = 0.0
eye = Vector(cfg["eye_mm"]) / 1000.0
cam = bpy.data.objects.new("Mask Camera", bpy.data.cameras.new("Mask Camera"))
sc.collection.objects.link(cam)
cam.location = eye
cam.rotation_euler = (math.radians(90), 0, 0)
cam.data.sensor_fit = "VERTICAL"
cam.data.angle = math.radians(float(cfg["fov"]))
sc.camera = cam
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = 1
sc.cycles.use_denoising = False
sc.cycles.pixel_filter_type = "BOX"
sc.cycles.filter_width = 0.01  # one sample at each pixel centre: exact flat colours
sc.render.image_settings.color_mode = "RGB"
sc.render.image_settings.color_depth = "8"
sc.view_settings.view_transform = "Standard"
sc.view_settings.look = "None"
sc.view_settings.exposure = 0.0
sc.view_settings.gamma = 1.0
w, h = cfg["frame"]
sc.render.resolution_x, sc.render.resolution_y = int(w), int(h)
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.filepath = cfg["out"]
bpy.ops.render.render(write_still=True)
json.dump({"colours": {p: round(c * 255) for p, c in COLOURS.items()}, "objects": counts},
          open(cfg["out"] + ".json", "w"), indent=1)
print("PART_MASK_DONE", cfg["out"], counts)
