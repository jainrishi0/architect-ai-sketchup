# Blender (background) renderer for Assets library previews: `blender -b --factory-startup -P thumb_blender.py -- jobs.json`
# jobs.json = {"jobs": [{"kind": "material" | "shrink", "out": png, ...}], "size": 512, "samples": 64, "result": result.json}
#   material: color, alpha, roughness, metallic, tile_mm, tint, category, maps {diff, rough, nor_gl}: a bevelled sample
#             board with a small sphere on it, lit by a soft three-point studio rig on a light-grey sweep (Coohom-style).
#             Every finish gets this same board + sphere. The studio has reflection cards (soft boxes, dark flags) hidden from
#             the camera, so metal and gloss have something to reflect and are never blank.
#   shrink:   src (a larger picture) -> out, size px, smooth filter (SketchUp renders 1024 px, the library shows 512); crop: true
#             first cuts a square around the piece (the studio backdrop is detected from the corners) and reports coverage.
# Writes result.json = {"ok": bool, "done": [{"out", "seconds"}], "errors": [...]} .
import json, math, sys, time, os
import bpy
from mathutils import Vector

BOARD = 0.6  # metres: one board; texture repeats follow the real tile size


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def pick_engine(sc, samples, size):
    sc.render.engine = 'CYCLES'
    cy = sc.cycles
    cy.samples = samples
    cy.use_denoising = True
    cy.device = 'CPU'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for kind in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI'):
            try:
                prefs.compute_device_type = kind
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == kind]
                if gpus:
                    for d in prefs.devices:
                        d.use = d.type == kind
                    cy.device = 'GPU'
                    break
            except Exception:
                continue
    except Exception:
        pass
    try:
        cy.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    sc.view_settings.exposure = -0.3
    sc.render.resolution_x = sc.render.resolution_y = size
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    try:
        sc.view_settings.view_transform = 'AgX'
    except Exception:
        pass
    try:
        sc.view_settings.look = 'AgX - High Contrast'
    except Exception:
        pass


def node(nt, kind, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def lin(c):
    # an sRGB value 0..255 as the linear colour Blender shades with (the finish colours are sRGB picks)
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def mean_luminance(image):
    # the texture's average brightness as Blender shades it (linear), to scale its grain around 1.0
    import numpy as np
    a = np.empty(image.size[0] * image.size[1] * image.channels, dtype=np.float32)
    image.pixels.foreach_get(a)
    a = a.reshape(-1, image.channels)[:, :3]
    if not image.is_float:  # byte pixels are the stored sRGB values
        a = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    lum = a @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    # the grain scaled around 1.0 by its mean, but never so far that its bright part burns out (a block wall's faces)
    y = max(float(lum.mean()), float(np.percentile(lum, 95)) / 1.15)
    return min(max(y, 0.02), 1.0)


def sock(sockets, ident):
    # the Mix node has one socket per data type under the same name: pick by identifier, never by name
    return next(s for s in sockets if s.identifier == ident)


def world(sc, strength=0.35):
    w = bpy.data.worlds.new('w')
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    # light-grey studio environment: brighter above, softer at the horizon (it is also what metal and gloss reflect)
    tc = node(nt, 'ShaderNodeTexCoord')
    sep = node(nt, 'ShaderNodeSeparateXYZ')
    ramp = node(nt, 'ShaderNodeValToRGB')
    bg = node(nt, 'ShaderNodeBackground')
    out = node(nt, 'ShaderNodeOutputWorld')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    nt.links.new(sep.outputs['Z'], ramp.inputs[0])
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0.55, 0.56, 0.58, 1)
    ramp.color_ramp.elements[1].position = 0.8
    ramp.color_ramp.elements[1].color = (0.95, 0.96, 0.98, 1)
    bg.inputs['Strength'].default_value = strength
    nt.links.new(ramp.outputs['Color'], bg.inputs['Color'])
    nt.links.new(bg.outputs[0], out.inputs[0])


def card(name, loc, target, size, strength, color=(1, 1, 1)):
    # a studio reflection card: an emissive (or black) plane that reflections see; the camera and shadows do not
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = (size[0], size[1], 1)
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('Z', 'Y').to_euler()
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = node(nt, 'ShaderNodeOutputMaterial')
    if strength > 0:
        em = node(nt, 'ShaderNodeEmission')
        em.inputs['Color'].default_value = (color[0], color[1], color[2], 1)
        em.inputs['Strength'].default_value = strength
        nt.links.new(em.outputs[0], out.inputs[0])
    else:
        bs = node(nt, 'ShaderNodeBsdfDiffuse')
        bs.inputs['Color'].default_value = (0.01, 0.01, 0.012, 1)
        nt.links.new(bs.outputs[0], out.inputs[0])
    o.data.materials.append(m)
    o.visible_camera = False
    o.visible_shadow = False
    return o


def studio_cards():
    t = (0, 0, 0.1)
    card('softbox_top', (0.0, -0.15, 1.6), t, (1.6, 1.0), 3.2)                      # big overhead soft box
    card('strip_left', (-1.5, -0.2, 0.55), t, (0.35, 1.5), 5.0, (1.0, 0.98, 0.95))  # tall strip, warm
    card('strip_right', (1.5, -0.4, 0.5), t, (0.5, 1.3), 3.0, (0.95, 0.97, 1.0))    # tall strip, cool
    card('flag_back', (0.0, 1.7, 0.6), t, (3.0, 1.0), 0.0)                          # dark flag behind: contrast for chrome
    card('flag_front', (0.0, -1.9, 0.35), t, (2.4, 0.5), 0.0)                       # dark band low in front


def area(name, loc, target, energy, size, color=(1, 1, 1)):
    d = bpy.data.lights.new(name, 'AREA')
    d.energy, d.size, d.color = energy, size, color
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    v = Vector(target) - Vector(loc)
    o.rotation_euler = v.to_track_quat('-Z', 'Y').to_euler()
    return o


def sweep(sc):
    # a flat light-grey floor that fades into the background (shadow of the sample falls on it)
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, 0))
    f = bpy.context.object
    m = bpy.data.materials.new('floor')
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.42, 0.43, 0.45, 1)  # linear: a light-grey sweep, so dark finishes can read dark
    b.inputs['Roughness'].default_value = 0.9
    f.data.materials.append(m)
    f.name = 'floor'


def tex(nt, path, color_space, scale):
    t = node(nt, 'ShaderNodeTexImage')
    t.image = bpy.data.images.load(path, check_existing=True)
    t.image.colorspace_settings.name = color_space
    t.interpolation = 'Smart'
    mp = node(nt, 'ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (scale, scale, 1)
    nt.links.new(mp.outputs[0], t.inputs['Vector'])
    return t, mp


def build_material(job):
    m = bpy.data.materials.new('sample')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = node(nt, 'ShaderNodeOutputMaterial')
    bsdf = node(nt, 'ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    col = [lin(c) for c in (job.get('color') or [200, 200, 200])[:3]]
    alpha = float(job.get('alpha') if job.get('alpha') is not None else 1.0)
    rough = float(job.get('roughness') if job.get('roughness') is not None else 0.5)
    metal = float(job.get('metallic') or 0.0)
    cat = str(job.get('category') or '').lower()
    maps = job.get('maps') or {}
    tile = job.get('tile_mm') or [600, 600]
    scale = max(0.4, min(8.0, BOARD * 1000.0 / max(float(tile[0]), 1.0)))
    tc = node(nt, 'ShaderNodeTexCoord')
    bsdf.inputs['Base Color'].default_value = (col[0], col[1], col[2], 1)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metal
    if maps.get('diff') and os.path.isfile(maps['diff']):
        t, mp = tex(nt, maps['diff'], 'sRGB', scale)
        nt.links.new(tc.outputs['UV'], mp.inputs['Vector'])
        if job.get('tint'):  # a tinted weave: the texture's grain only (its own hue dropped: rough_linen is blue), around the finish colour
            bw = node(nt, 'ShaderNodeRGBToBW')
            nt.links.new(t.outputs['Color'], bw.inputs['Color'])
            gain = node(nt, 'ShaderNodeMath', operation='MULTIPLY')
            nt.links.new(bw.outputs['Val'], gain.inputs[0])
            gain.inputs[1].default_value = 1.0 / mean_luminance(t.image)
            gain.use_clamp = True  # no base colour over 1: a high-contrast block wall glowed like glass
            mix = node(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
            sock(mix.inputs, 'Factor_Float').default_value = 1.0
            nt.links.new(gain.outputs['Value'], sock(mix.inputs, 'A_Color'))
            sock(mix.inputs, 'B_Color').default_value = (col[0], col[1], col[2], 1)
            nt.links.new(sock(mix.outputs, 'Result_Color'), bsdf.inputs['Base Color'])
        else:
            nt.links.new(t.outputs['Color'], bsdf.inputs['Base Color'])
        if maps.get('rough') and os.path.isfile(maps['rough']):
            r, rm = tex(nt, maps['rough'], 'Non-Color', scale)
            nt.links.new(tc.outputs['UV'], rm.inputs['Vector'])
            nt.links.new(r.outputs['Color'], bsdf.inputs['Roughness'])
        if maps.get('nor_gl') and os.path.isfile(maps['nor_gl']):
            n, nm = tex(nt, maps['nor_gl'], 'Non-Color', scale)
            nt.links.new(tc.outputs['UV'], nm.inputs['Vector'])
            nmap = node(nt, 'ShaderNodeNormalMap')
            nmap.inputs['Strength'].default_value = 1.0
            nt.links.new(n.outputs['Color'], nmap.inputs['Color'])
            nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
    if cat == 'glass':
        bsdf.inputs['Transmission Weight'].default_value = 1.0
        bsdf.inputs['Roughness'].default_value = min(max(rough, 0.03), 0.7)  # clear glass sharp, frosted / fluted soft
        bsdf.inputs['IOR'].default_value = 1.45
        bsdf.inputs['Base Color'].default_value = (min(col[0] + 0.55, 1) * 0.55 + 0.4, min(col[1] + 0.55, 1) * 0.55 + 0.42, min(col[2] + 0.55, 1) * 0.55 + 0.44, 1)
    elif alpha < 0.98:  # a sheer curtain, an insect mesh: the board shows through
        bsdf.inputs['Alpha'].default_value = max(alpha, 0.35)
    if cat in ('fabric', 'leather') and 'Sheen Weight' in bsdf.inputs:
        bsdf.inputs['Sheen Weight'].default_value = 0.4 if cat == 'fabric' else 0.0
    if cat in ('wood', 'laminate', 'board', 'stone', 'tile', 'paint') and metal < 0.5 and 'Coat Weight' in bsdf.inputs and rough < 0.45:
        bsdf.inputs['Coat Weight'].default_value = 0.35
        bsdf.inputs['Coat Roughness'].default_value = 0.08
    if metal > 0.5 and rough >= 0.25 and not maps.get('diff'):  # brushed metal: fine streaks along one direction
        nz = node(nt, 'ShaderNodeTexNoise')
        nz.inputs['Scale'].default_value = 60.0
        nz.inputs['Detail'].default_value = 6.0
        mp = node(nt, 'ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (1.0, 90.0, 1.0)
        nt.links.new(tc.outputs['UV'], mp.inputs['Vector'])
        nt.links.new(mp.outputs[0], nz.inputs['Vector'])
        bump = node(nt, 'ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.08
        bump.inputs['Distance'].default_value = 0.002
        nt.links.new(nz.outputs['Fac'], bump.inputs['Height'])
        nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def make_board(mat, glass):
    # a square board 0.6 m: bevelled edge, 45 mm thick (cube UVs map the whole face 0..1)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.0225))
    b = bpy.context.object
    b.scale = (BOARD, BOARD, 0.045)
    bpy.ops.object.transform_apply(scale=True)
    bv = b.modifiers.new('bevel', 'BEVEL')
    bv.width = 0.011
    bv.segments = 4
    bv.limit_method = 'ANGLE'
    b.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    try:
        b.data.use_auto_smooth = True
    except Exception:
        pass
    b.rotation_euler = (0, 0, math.radians(0))
    # sphere resting on the board's front-right corner: shows gloss and how the pattern scales
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.115, segments=64, ring_count=32, location=(0.2, -0.18, 0.045 + 0.115))
    s = bpy.context.object
    bpy.ops.object.shade_smooth()
    s.data.materials.append(mat)
    return b, s


def camera(sc, loc, target, lens=70):
    c = bpy.data.cameras.new('cam')
    c.lens = lens
    o = bpy.data.objects.new('cam', c)
    sc.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = o
    return o


def render_material(job, size, samples):
    reset()
    sc = bpy.context.scene
    pick_engine(sc, samples, size)
    world(sc)
    sweep(sc)
    studio_cards()
    mat = build_material(job)
    lum = sum(c / 255.0 for c in (job.get('color') or [200, 200, 200])[:3]) / 3.0
    # a dark finish must read dark and a white one must not burn out: a gentle auto-exposure around a low base
    sc.view_settings.exposure = -2.0 + 1.1 * min(1.0, max(0.0, (lum - 0.3) / 0.6))
    make_board(mat, False)
    # key, fill, rim
    area('key', (-0.9, -1.1, 1.3), (0, 0, 0.05), 140, 1.2)
    area('fill', (1.4, -0.7, 0.6), (0, 0, 0.05), 25, 1.6, (0.9, 0.95, 1.0))
    area('rim', (0.3, 1.2, 1.1), (0, 0, 0.05), 60, 0.8, (1.0, 0.96, 0.9))
    camera(sc, (0.0, -1.08, 0.9), (0.03, 0.0, 0.06), 58)  # board and sphere centred with air around them
    sc.render.filepath = job['out']
    bpy.ops.render.render(write_still=True)


def shrink(job, size):
    img = bpy.data.images.load(job['src'])
    stats = {}
    if job.get('crop'):
        # a furniture picture is cut to a square around the piece (everything that is not backdrop) with a margin
        import numpy as np
        w, h = img.size
        a = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(a)
        a = a.reshape(h, w, 4)
        rgb = a[:, :, :3]
        corners = np.concatenate([rgb[:8, :8].reshape(-1, 3), rgb[:8, -8:].reshape(-1, 3), rgb[-8:, :8].reshape(-1, 3), rgb[-8:, -8:].reshape(-1, 3)])
        bg = np.median(corners, axis=0)
        mask = np.abs(rgb - bg).max(axis=2) > 0.08
        stats['coverage'] = round(float(mask.mean()), 5)
        stats['mean'] = round(float(rgb.mean()), 4)
        ys, xs = np.where(mask)
        box = job.get('box')  # the piece's 3D box as SketchUp projected it (-1..1, y up): exact, whatever the colours
        if box:
            x0, x1 = (box[0] + 1) / 2.0 * w, (box[1] + 1) / 2.0 * w
            y0, y1 = (box[2] + 1) / 2.0 * h, (box[3] + 1) / 2.0 * h  # Blender rows count from the bottom
            side = max(x1 - x0, y1 - y0) * 1.06
            side = int(min(max(side, 0.45 * min(w, h)), min(w, h)))
            cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            ox = int(min(max(cx - side / 2.0, 0), w - side))
            oy = int(min(max(cy - side / 2.0, 0), h - side))
            if side < min(w, h):
                piece = np.ascontiguousarray(a[oy:oy + side, ox:ox + side, :])
                c = bpy.data.images.new('crop', side, side, alpha=True)
                c.pixels.foreach_set(piece.reshape(-1))
                img = c
                stats['crop'] = [ox, oy, side, 'box']
        elif xs.size > 200:
            x0, x1 = np.percentile(xs, [0.2, 99.8])
            y0, y1 = np.percentile(ys, [0.2, 99.8])
            side = max(x1 - x0, y1 - y0) * 1.16
            side = int(min(max(side, 0.5 * min(w, h)), min(w, h)))
            cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            ox = int(min(max(cx - side / 2.0, 0), w - side))
            oy = int(min(max(cy - side / 2.0, 0), h - side))
            if side < min(w, h):
                piece = np.ascontiguousarray(a[oy:oy + side, ox:ox + side, :])
                c = bpy.data.images.new('crop', side, side, alpha=True)
                c.pixels.foreach_set(piece.reshape(-1))
                img = c
                stats['crop'] = [ox, oy, side]
    img.scale(size, size)
    img.filepath_raw = job['out']
    img.file_format = 'PNG'
    img.save()
    return stats


def main():
    spec = json.load(open(sys.argv[sys.argv.index('--') + 1]))
    size = int(spec.get('size') or 512)
    samples = int(spec.get('samples') or 64)
    done, errors = [], []
    for job in spec['jobs']:
        t = time.time()
        try:
            extra = {}
            if job['kind'] == 'shrink':
                extra = shrink(job, size) or {}
            else:
                render_material(job, size, samples)
            done.append(dict(extra, out=job['out'], name=os.path.basename(job['out']), seconds=round(time.time() - t, 2)))
        except Exception as e:  # one bad material must not lose the rest of the batch
            errors.append({'out': job.get('out'), 'name': os.path.basename(job.get('out') or ''), 'error': '%s: %s' % (type(e).__name__, e)})
    tmp = spec['result'] + '.tmp'
    json.dump({'ok': not errors, 'done': done, 'errors': errors}, open(tmp, 'w'))
    os.replace(tmp, spec['result'])


main()
