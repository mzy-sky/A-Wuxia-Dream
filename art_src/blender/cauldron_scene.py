# -*- coding: utf-8 -*-
"""Blender low-poly bronze alchemy cauldron scene for 一个武侠梦.

Run:
  blender.exe -b --factory-startup -P art_src/blender/cauldron_scene.py

Outputs:
  art_src/blender/cauldron_render.png     (840x720 RGBA, 2x supersampled source)
  docs/big_cauldron_render_raw.png        (same raw render kept as reference preview)

After that, tools/art_items.py pixelates/post-processes the render into
assets/art/ui/big_cauldron.png (420x360).
"""
import bpy
import bmesh
import math
import os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
RENDER_OUT = os.path.join(HERE, "cauldron_render.png")
DOCS_RAW = os.path.join(ROOT, "docs", "big_cauldron_render_raw.png")
TEXTURE = os.path.join(HERE, "cauldron_body_tex.png")

SEG = 32


# ----------------------------------------------------------------------------
# scene / helpers
# ----------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def look_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()


def new_mat(name, base=(0.4, 0.3, 0.2), metallic=0.0, rough=0.5,
            emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*base, 1.0)
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = rough
    if emission is not None:
        try:
            bsdf.inputs['Emission Color'].default_value = (*emission, 1.0)
            bsdf.inputs['Emission Strength'].default_value = emission_strength
        except KeyError:
            bsdf.inputs['Emission'].default_value = (*emission, 1.0)
    return mat


def add_obj(mesh, mat=None, name="obj"):
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


# ----------------------------------------------------------------------------
# materials
# ----------------------------------------------------------------------------
bronze = new_mat("Bronze", base=(0.36, 0.20, 0.07), metallic=0.9, rough=0.36)
gold = new_mat("Gold", base=(0.78, 0.52, 0.16), metallic=1.0, rough=0.28)
gold_glow = new_mat("GoldGlow", base=(0.95, 0.72, 0.26), metallic=0.55, rough=0.30,
                    emission=(1.0, 0.55, 0.15), emission_strength=0.9)
pill_mat = new_mat("PillGlow", base=(0.82, 0.58, 0.22), metallic=0.35, rough=0.32,
                   emission=(1.0, 0.58, 0.18), emission_strength=0.30)
dark = new_mat("DarkBronze", base=(0.11, 0.08, 0.05), metallic=0.7, rough=0.55)
ember = new_mat("Ember", base=(1.0, 0.36, 0.06), metallic=0.0, rough=0.5,
                emission=(1.0, 0.32, 0.05), emission_strength=5.0)
ember_bright = new_mat("EmberBright", base=(1.0, 0.72, 0.25), metallic=0.0, rough=0.5,
                       emission=(1.0, 0.62, 0.18), emission_strength=7.0)

# give bronze a little procedural patina / gold fleck so it doesn't look sterile
def add_bronze_patina(mat):
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    tex = nt.nodes.new('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value = 5.5
    tex.inputs['Detail'].default_value = 4.0
    tex.inputs['Roughness'].default_value = 0.62
    tex.inputs['Distortion'].default_value = 0.35
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'EASE'
    stops = ramp.color_ramp.elements
    stops[0].position = 0.32
    stops[0].color = (0.085, 0.13, 0.095, 1.0)     # dark verdigris
    stops[1].position = 0.68
    stops[1].color = (0.55, 0.32, 0.11, 1.0)       # warm bronze
    mid = ramp.color_ramp.elements.new(0.50)
    mid.color = (0.26, 0.17, 0.06, 1.0)
    nt.links.new(tex.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    # roughness variation
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.0
    mr.inputs['From Max'].default_value = 1.0
    mr.inputs['To Min'].default_value = 0.22
    mr.inputs['To Max'].default_value = 0.62
    nt.links.new(tex.outputs['Fac'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], bsdf.inputs['Roughness'])
    # bump
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.18
    bump.inputs['Distance'].default_value = 0.08
    nt.links.new(tex.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

add_bronze_patina(bronze)

# ----------------------------------------------------------------------------
# lathe body (profile from bottom outer centre -> rim -> inner wall -> floor)
# ----------------------------------------------------------------------------
body_profile = [
    (0.00, 0.96), (0.30, 0.96), (0.58, 0.99), (0.86, 1.07),
    (1.11, 1.21), (1.29, 1.41), (1.40, 1.65), (1.42, 1.86),
    (1.37, 2.06), (1.30, 2.25), (1.27, 2.40),
    (1.31, 2.50), (1.41, 2.57), (1.46, 2.66), (1.45, 2.74),
    (1.39, 2.80), (1.30, 2.84), (1.21, 2.82),
    (1.16, 2.75), (1.15, 2.62), (1.12, 2.42), (1.07, 2.25),
    (0.97, 2.12), (0.80, 2.05), (0.00, 2.02),
]


def lathe_mesh(profile, segs=SEG, uv_center=0.5):
    zmin = min(z for _, z in profile)
    zmax = max(z for _, z in profile)
    verts = []
    ring = []  # per profile index: list of vertex indices, or a single int for pole
    for r, z in profile:
        if r <= 1e-8:
            ring.append(len(verts))
            verts.append((0.0, 0.0, z))
        else:
            ids = []
            for j in range(segs):
                a = 2 * math.pi * j / segs
                ids.append(len(verts))
                verts.append((r * math.sin(a), -r * math.cos(a), z))
            ring.append(ids)
    faces = []
    uvs = []  # per face corner uv list

    def uv_of(i, j):
        _, z = profile[i]
        return (uv_center + j / segs, (z - zmin) / (zmax - zmin))

    for i in range(len(profile) - 1):
        a, b = ring[i], ring[i + 1]
        pole_a = isinstance(a, int)
        pole_b = isinstance(b, int)
        for j in range(segs):
            j2 = (j + 1) % segs
            if pole_a and pole_b:
                continue
            if pole_a:
                faces.append((a, b[j2], b[j]))
                uvs.append([uv_of(i, 0), uv_of(i + 1, j + 1), uv_of(i + 1, j)])
            elif pole_b:
                faces.append((a[j], a[j2], b))
                uvs.append([uv_of(i, j), uv_of(i, j + 1), uv_of(i + 1, 0)])
            else:
                faces.append((a[j], a[j2], b[j2], b[j]))
                uvs.append([uv_of(i, j), uv_of(i, j + 1),
                            uv_of(i + 1, j + 1), uv_of(i + 1, j)])
    mesh = bpy.data.meshes.new("CauldronBody")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    uv_layer = mesh.uv_layers.new(name="UVMap")
    li = 0
    for fi, poly in enumerate(mesh.polygons):
        for k in range(poly.loop_total):
            uv_layer.data[poly.loop_start + k].uv = uvs[fi][k]
        poly.use_smooth = True
    return mesh


body_mesh = lathe_mesh(body_profile, SEG)
body = add_obj(body_mesh, bronze, "CauldronBody")

# optional painted ornament texture on the body ---------------------------------
if os.path.exists(TEXTURE):
    img = bpy.data.images.load(TEXTURE, check_existing=True)
    mat = bpy.data.materials.new("BronzeOrnament")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    bsdf.inputs['Metallic'].default_value = 0.86
    bsdf.inputs['Roughness'].default_value = 0.38
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = img
    tex.extension = 'REPEAT'
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    # roughness variation from object-space noise
    texco = nt.nodes.new('ShaderNodeTexCoord')
    noise = nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 6.0
    noise.inputs['Detail'].default_value = 3.0
    nt.links.new(texco.outputs['Object'], noise.inputs['Vector'])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.25
    mr.inputs['From Max'].default_value = 0.75
    mr.inputs['To Min'].default_value = 0.26
    mr.inputs['To Max'].default_value = 0.56
    nt.links.new(noise.outputs['Fac'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], bsdf.inputs['Roughness'])
    # ornament luminance drives a small bump relief
    bw = nt.nodes.new('ShaderNodeRGBToBW')
    nt.links.new(tex.outputs['Color'], bw.inputs['Color'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.45
    bump.inputs['Distance'].default_value = 0.045
    nt.links.new(bw.outputs['Val'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    body.data.materials.clear()
    body.data.materials.append(mat)

# ----------------------------------------------------------------------------
# decorative raised bands + studs (small spheres) around belly
# ----------------------------------------------------------------------------
band_defs = [(1.30, 1.33), (2.20, 2.23)]
for bi, (z0, z1) in enumerate(band_defs):
    # find radius by interpolation from profile
    def radius_at(z):
        for (ra, za), (rb, zb) in zip(body_profile, body_profile[1:]):
            if za <= z <= zb:
                t = (z - za) / max(1e-9, zb - za)
                return ra + (rb - ra) * t
        return 1.3
    r0 = radius_at(z0) + 0.015
    r1 = radius_at(z1) + 0.02
    prof = [(r0, z0), (r1, z0 + 0.015), (r1, z1 - 0.015), (r0, z1)]
    bm = lathe_mesh(prof, SEG)
    add_obj(bm, gold, "Band%d" % bi)

# studs: two rings of small hemispheres
stud_mat = gold_glow
for (zs, count, rs, start_angle) in [(2.26, 24, 0.052, 0.0), (1.49, 20, 0.048, 0.13)]:
    def radius_at(z):
        for (ra, za), (rb, zb) in zip(body_profile, body_profile[1:]):
            if za <= z <= zb:
                t = (z - za) / max(1e-9, zb - za)
                return ra + (rb - ra) * t
        return 1.3
    rr = radius_at(zs)
    for k in range(count):
        a = 2 * math.pi * k / count + start_angle
        x = rr * math.sin(a)
        y = -rr * math.cos(a)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=6, radius=rs,
                                             location=(x * 0.995, y * 0.995, zs))
        o = bpy.context.object
        o.name = "Stud"
        o.scale = (1, 1, 0.75)
        o.data.materials.append(stud_mat)

# ----------------------------------------------------------------------------
# three legs (curved, tapered, with broad hoof feet)
# ----------------------------------------------------------------------------
def tube_mesh(points, radii, segs=10, name="tube"):
    """Simple tube along a polyline, rings perpendicular-ish to z axis."""
    verts = []
    faces = []
    n = len(points)
    for i, ((x, y, z), r) in enumerate(zip(points, radii)):
        if i == 0:
            tx, ty, tz = points[1][0] - x, points[1][1] - y, points[1][2] - z
        elif i == n - 1:
            tx, ty, tz = x - points[i - 1][0], y - points[i - 1][1], z - points[i - 1][2]
        else:
            tx, ty, tz = points[i + 1][0] - points[i - 1][0], points[i + 1][1] - points[i - 1][1], points[i + 1][2] - points[i - 1][2]
        # build a frame: e1 horizontal perpendicular to tangent's xy
        t = Vector((tx, ty, tz)).normalized()
        ref = Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0))
        e1 = t.cross(ref).normalized()
        e2 = t.cross(e1).normalized()
        for j in range(segs):
            a = 2 * math.pi * j / segs
            verts.append((x + r * (math.cos(a) * e1.x + math.sin(a) * e2.x),
                          y + r * (math.cos(a) * e1.y + math.sin(a) * e2.y),
                          z + r * (math.cos(a) * e1.z + math.sin(a) * e2.z)))
    for i in range(n - 1):
        for j in range(segs):
            a = i * segs + j
            b = i * segs + (j + 1) % segs
            c = (i + 1) * segs + (j + 1) % segs
            d = (i + 1) * segs + j
            faces.append((a, b, c, d))
    # caps
    faces.append(tuple(reversed(range(segs))))
    faces.append(tuple(range((n - 1) * segs, n * segs)))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    return me


def leg_points(angle_deg, r_base=0.74):
    a = math.radians(angle_deg)
    sx, sy = math.sin(a), -math.cos(a)
    # top, knee, shin, ankle, hoof, floor
    return [
        (sx * r_base * 0.82, sy * r_base * 0.82, 1.26),
        (sx * r_base * 0.92, sy * r_base * 0.92, 1.00),
        (sx * r_base * 1.06, sy * r_base * 1.06, 0.72),
        (sx * r_base * 1.13, sy * r_base * 1.13, 0.42),
        (sx * r_base * 1.17, sy * r_base * 1.17, 0.17),
        (sx * r_base * 1.21, sy * r_base * 1.21, 0.055),
    ]


leg_radii = [0.235, 0.20, 0.155, 0.125, 0.15, 0.20]
for ang in (0.0, 122.0, -122.0):
    pts = leg_points(ang)
    me = tube_mesh(pts, leg_radii, segs=12, name="Leg")
    add_obj(me, bronze, "Leg_%d" % int(ang))

# toe / hoof pads: little flattened ellipsoids in front of each foot
for ang in (0.0, 122.0, -122.0):
    a = math.radians(ang)
    sx, sy = math.sin(a), -math.cos(a)
    for off in (-1, 0, 1):
        # tangent direction around the leg
        tx, ty = math.cos(a), math.sin(a)
        px = sx * 0.9 + tx * off * 0.115
        py = sy * 0.9 + ty * off * 0.115
        bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=0.115,
                                             location=(px, py, 0.085))
        o = bpy.context.object
        o.scale = (1, 1.0, 0.62)
        o.data.materials.append(bronze)

# ----------------------------------------------------------------------------
# two upright loop handles (立耳) on the rim
# ----------------------------------------------------------------------------
def handle_mesh(side):
    """Rounded arch hoop (立耳) in the XZ plane with a swept square section."""
    cx = 1.04 * side
    half = 0.255
    z0 = 2.78
    top = 3.37
    rad = 0.16
    w = 0.18
    depth = 0.19
    xl = cx - half
    xr = cx + half
    path = [(xl, z0), (xl, top - rad)]
    for k in range(1, 6):
        a = math.pi - (math.pi / 2) * (k / 5)
        path.append((xl + rad + rad * math.cos(a), top - rad + rad * math.sin(a)))
    path.append((xr - rad, top))
    for k in range(1, 6):
        a = math.pi / 2 - (math.pi / 2) * (k / 5)
        path.append((xr - rad + rad * math.cos(a), top - rad + rad * math.sin(a)))
    path.append((xr, z0))

    verts = []
    n = len(path)
    for i, (px, pz) in enumerate(path):
        if i == 0:
            tx, tz = path[1][0] - px, path[1][1] - pz
        elif i == n - 1:
            tx, tz = px - path[i - 1][0], pz - path[i - 1][1]
        else:
            tx, tz = path[i + 1][0] - path[i - 1][0], path[i + 1][1] - path[i - 1][1]
        ln = math.hypot(tx, tz) or 1.0
        nx, nz = -tz / ln, tx / ln
        ox, oz = nx * w * 0.5, nz * w * 0.5
        for (y, xx, zz) in [(-depth / 2, px - ox, pz - oz), (depth / 2, px - ox, pz - oz),
                            (depth / 2, px + ox, pz + oz), (-depth / 2, px + ox, pz + oz)]:
            verts.append((xx, y, zz))
    faces = []
    for i in range(n - 1):
        for j in range(4):
            a = i * 4 + j
            b = i * 4 + (j + 1) % 4
            c = (i + 1) * 4 + (j + 1) % 4
            d = (i + 1) * 4 + j
            faces.append((a, b, c, d))
    faces.append((3, 2, 1, 0))
    faces.append(tuple((n - 1) * 4 + j for j in range(4)))
    me = bpy.data.meshes.new("Handle")
    me.from_pydata(verts, [], faces)
    me.validate()
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    obj = add_obj(me, bronze, "Handle_%d" % side)
    mod = obj.modifiers.new("Bevel", 'BEVEL')
    mod.width = 0.028
    mod.segments = 2
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(40)
    for p in me.polygons:
        p.use_smooth = True
    return obj

handle_mesh(-1)
handle_mesh(1)

# ----------------------------------------------------------------------------
# inner glow pool + floating pill
# ----------------------------------------------------------------------------
# luminous molten pool surface inside the mouth (procedural lava glow)
lava = bpy.data.materials.new("Lava")
lava.use_nodes = True
lb = lava.node_tree.nodes.get('Principled BSDF')
lb.inputs['Base Color'].default_value = (0.25, 0.05, 0.01, 1.0)
lb.inputs['Roughness'].default_value = 0.45
lt = lava.node_tree.nodes.new('ShaderNodeTexNoise')
lt.inputs['Scale'].default_value = 5.0
lt.inputs['Detail'].default_value = 4.0
lt.inputs['Distortion'].default_value = 2.2
lt.inputs['Roughness'].default_value = 0.65
lr = lava.node_tree.nodes.new('ShaderNodeValToRGB')
lr.color_ramp.interpolation = 'EASE'
lr.color_ramp.elements[0].position = 0.30
lr.color_ramp.elements[0].color = (0.12, 0.015, 0.0, 1.0)
lr.color_ramp.elements[1].position = 0.72
lr.color_ramp.elements[1].color = (1.0, 0.55, 0.10, 1.0)
e2 = lr.color_ramp.elements.new(0.50)
e2.color = (0.8, 0.14, 0.02, 1.0)
lava.node_tree.links.new(lt.outputs['Fac'], lr.inputs['Fac'])
lava.node_tree.links.new(lr.outputs['Color'], lb.inputs['Emission Color'])
lb.inputs['Emission Strength'].default_value = 3.0

bpy.ops.mesh.primitive_circle_add(vertices=32, radius=0.98, fill_type='NGON',
                                  location=(0, 0, 2.47))
pool = bpy.context.object
pool.name = "GlowPool"
pool.data.materials.append(lava)
bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=0.26,
                                     location=(0, 0, 3.18))
orb = bpy.context.object
orb.name = "FloatingPill"
orb.scale = (1, 1, 1.05)
orb.data.materials.append(pill_mat)
bpy.ops.object.shade_smooth()

# ----------------------------------------------------------------------------
# lights & camera
# ----------------------------------------------------------------------------
# key: warm from upper-left-front
key_data = bpy.data.lights.new("Key", 'AREA')
key_data.energy = 900
key_data.size = 4.0
key_data.color = (1.0, 0.78, 0.55)
key = bpy.data.objects.new("Key", key_data)
bpy.context.collection.objects.link(key)
key.location = (-3.8, -4.8, 6.6)
look_at(key, (0, 0, 1.9))

# cool teal rim from right-rear
rim_data = bpy.data.lights.new("Rim", 'AREA')
rim_data.energy = 900
rim_data.size = 4.0
rim_data.color = (0.42, 0.86, 0.83)
rim = bpy.data.objects.new("Rim", rim_data)
bpy.context.collection.objects.link(rim)
rim.location = (4.6, 3.6, 4.6)
look_at(rim, (0, 0, 1.9))

# warm underlight from the hearth / embers
fire_data = bpy.data.lights.new("FireGlow", 'POINT')
fire_data.energy = 500
fire_data.color = (1.0, 0.38, 0.10)
fire_data.shadow_soft_size = 0.4
fire = bpy.data.objects.new("FireGlow", fire_data)
bpy.context.collection.objects.link(fire)
fire.location = (0.0, -1.8, 0.75)

# front fill to keep the mask readable
fill_data = bpy.data.lights.new("Fill", 'AREA')
fill_data.energy = 200
fill_data.size = 5.0
fill_data.color = (0.72, 0.86, 1.0)
fill = bpy.data.objects.new("Fill", fill_data)
bpy.context.collection.objects.link(fill)
fill.location = (0.6, -5.5, 3.0)
look_at(fill, (0, 0, 2.0))

# light for the floating pill (top warm glow)
top_data = bpy.data.lights.new("TopGlow", 'POINT')
top_data.energy = 160
top_data.color = (1.0, 0.68, 0.28)
top = bpy.data.objects.new("TopGlow", top_data)
bpy.context.collection.objects.link(top)
top.location = (0, -0.5, 3.7)

# world: dim blue night
world = bpy.data.worlds.new("NightWorld")
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.015, 0.022, 0.036, 1.0)
bg.inputs[1].default_value = 0.6
scene.world = world

# camera: orthographic, slight top-down 3/4 view
cam_data = bpy.data.cameras.new("Camera")
cam_data.type = 'ORTHO'
cam_data.ortho_scale = 5.05
cam = bpy.data.objects.new("Camera", cam_data)
bpy.context.collection.objects.link(cam)
cam.location = (0, -10.0, 5.2)
look_at(cam, (0, 0, 1.95))
scene.camera = cam

# ----------------------------------------------------------------------------
# render settings
# ----------------------------------------------------------------------------
scene.render.engine = 'BLENDER_EEVEE'
scene.render.resolution_x = 840
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.image_settings.color_depth = '8'
try:
    scene.eevee.taa_render_samples = 64
except Exception as e:
    print("eevee samples", e)
for attr, val in [("use_raytracing", True), ("use_shadows", True),
                  ("use_gtao", True)]:
    try:
        setattr(scene.eevee, attr, val)
    except Exception as e:
        print("eevee attr", attr, e)

try:
    scene.view_settings.view_transform = 'Standard'
except Exception as e:
    print("view transform Standard failed:", e)
try:
    scene.view_settings.look = 'Medium High Contrast'
except Exception as e:
    print("look failed:", e)
scene.view_settings.exposure = 0.0

# render
os.makedirs(HERE, exist_ok=True)
scene.render.filepath = RENDER_OUT
bpy.ops.render.render(write_still=True)
os.makedirs(os.path.dirname(DOCS_RAW), exist_ok=True)
scene.render.filepath = DOCS_RAW
bpy.ops.render.render(write_still=True)
print("CAULDRON_RENDER_DONE", RENDER_OUT, DOCS_RAW)
