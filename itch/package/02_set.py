# =====================================================================================
#  STAGE 02  -  the living room (complete, lived-in): sofa, armchair with a solid back he can grab, coffee table,
#               rug, floor lamp, wall pictures, window light, plant, books, cushions.
#  Run:  blender -b --python 02_set.py          (reads build/01_character.blend + build/measures.json)
#  Out:  build/02_set.blend
#  Everything is procedural (no image textures) so nothing can render magenta; the chair is placed from the measured
#  character so the back rail sits inside his ~0.50 m arm reach (layout() in common.py).
#  Camera looks along +Y: sofa on the back wall (y~3.4), window in the left wall, camera side is open.
# =====================================================================================
import os, sys, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import bpy
from mathutils import Vector

RX0, RX1, RY0, RY1, RH = -2.3, 2.3, -1.6, 3.4, 2.6     # room box

def main():
    C.open_blend(C.build_path("01_character.blend"))
    M = C.load_measures(); L = C.layout(M)
    R = C.collection("LivingRoom"); rnd = random.Random(11)
    mats = make_materials()

    # ---------------- shell
    C.box("Floor", (RX1 - RX0, RY1 - RY0, 0.05), ((RX0 + RX1) / 2, (RY0 + RY1) / 2, -0.025), mats["floor"], R)
    C.box("Ceiling", (RX1 - RX0, RY1 - RY0, 0.05), ((RX0 + RX1) / 2, (RY0 + RY1) / 2, RH + 0.025), mats["paint"], R)
    C.box("Wall_Back", (RX1 - RX0, 0.1, RH), (0, RY1 + 0.05, RH / 2), mats["wall"], R)
    C.box("Wall_Right", (0.1, RY1 - RY0, RH), (RX1 + 0.05, (RY0 + RY1) / 2, RH / 2), mats["wall"], R)
    C.box("Wall_Front", (RX1 - RX0, 0.1, RH), (0, RY0 - 0.05, RH / 2), mats["wall"], R)          # behind the camera
    # left wall with a window opening y 0.4..2.2, z 0.9..2.15
    wx = RX0 - 0.05
    C.box("WallL_below", (0.1, RY1 - RY0, 0.9), (wx, (RY0 + RY1) / 2, 0.45), mats["wall"], R)
    C.box("WallL_above", (0.1, RY1 - RY0, RH - 2.15), (wx, (RY0 + RY1) / 2, 2.15 + (RH - 2.15) / 2), mats["wall"], R)
    C.box("WallL_front", (0.1, 0.4 - RY0, 1.25), (wx, (RY0 + 0.4) / 2, 1.525), mats["wall"], R)
    C.box("WallL_back", (0.1, RY1 - 2.2, 1.25), (wx, (2.2 + RY1) / 2, 1.525), mats["wall"], R)
    for nm, sz, loc in (("WinFrame_T", (0.12, 1.9, 0.06), (RX0, 1.3, 2.15)), ("WinFrame_B", (0.14, 1.9, 0.06), (RX0 + 0.02, 1.3, 0.9)),
                        ("WinFrame_L", (0.12, 0.06, 1.25), (RX0, 0.4, 1.525)), ("WinFrame_R", (0.12, 0.06, 1.25), (RX0, 2.2, 1.525)),
                        ("WinBar_V", (0.06, 0.04, 1.25), (RX0, 1.3, 1.525)), ("WinBar_H", (0.06, 1.8, 0.04), (RX0, 1.3, 1.525))):
        C.box(nm, sz, loc, mats["white"], R)
    C.box("OutsideSky", (0.05, 8, 5), (RX0 - 3.0, 1.3, 1.6), mats["sky"], R)                  # what you see through the window
    C.box("Curtain_L", (0.05, 0.42, 1.95), (RX0 + 0.09, 0.2, 1.2), mats["curtain"], R, bevel=0.01)
    C.box("Curtain_R", (0.05, 0.42, 1.95), (RX0 + 0.09, 2.4, 1.2), mats["curtain"], R, bevel=0.01)
    for nm, sz, loc in (("Skirt_Back", (RX1 - RX0, 0.02, 0.10), (0, RY1 - 0.01, 0.05)), ("Skirt_Right", (0.02, RY1 - RY0, 0.10), (RX1 - 0.01, (RY0 + RY1) / 2, 0.05)),
                        ("Skirt_Left", (0.02, RY1 - RY0, 0.10), (RX0 + 0.01, (RY0 + RY1) / 2, 0.05))):
        C.box(nm, sz, loc, mats["white"], R)

    # ---------------- rug + coffee table + props
    C.box("Rug_Border", (2.7, 1.9, 0.012), (-0.1, 1.45, 0.006), mats["rug_border"], R, bevel=0.004)
    C.box("Rug", (2.45, 1.65, 0.016), (-0.1, 1.45, 0.008), mats["rug"], R, bevel=0.004)
    tz = 0.42; tx, ty = -0.15, 1.05
    C.box("Table_Top", (1.10, 0.55, 0.045), (tx, ty, tz - 0.0225), mats["wood"], R, bevel=0.008)
    C.box("Table_Shelf", (0.98, 0.45, 0.025), (tx, ty, 0.15), mats["wood"], R, bevel=0.005)
    for sx in (-1, 1):
        for sy in (-1, 1): C.box(f"Table_Leg_{sx}{sy}", (0.05, 0.05, tz - 0.045), (tx + sx * 0.50, ty + sy * 0.23, (tz - 0.045) / 2), mats["wood"], R, bevel=0.006)
    C.box("Book_1", (0.28, 0.20, 0.032), (tx - 0.30, ty + 0.02, tz + 0.016), mats["book1"], R, rot=(0, 0, math.radians(8)), bevel=0.003)
    C.box("Book_2", (0.24, 0.17, 0.026), (tx - 0.29, ty + 0.03, tz + 0.045), mats["book2"], R, rot=(0, 0, math.radians(-12)), bevel=0.003)
    C.cyl("Mug", 0.038, 0.09, (tx + 0.28, ty - 0.08, tz + 0.045), mats["ceramic"], R)
    C.box("Remote", (0.05, 0.17, 0.02), (tx + 0.05, ty + 0.1, tz + 0.01), mats["plastic"], R, rot=(0, 0, math.radians(25)), bevel=0.006)
    C.cyl("Bowl", 0.10, 0.045, (tx + 0.33, ty + 0.12, tz + 0.0225), mats["ceramic"], R, r2=0.07)

    # ---------------- sofa (against the back wall, seat front at SOFA_FRONT_Y, seat top at SOFA_SEAT_Z)
    sy0 = C.SOFA_FRONT_Y; sz = C.SOFA_SEAT_Z
    C.box("Sofa_Base", (2.2, 0.95, 0.22), (0, sy0 + 0.475, 0.19), mats["sofa"], R, bevel=0.02)
    for sx in (-1, 1):
        for sy in (0.12, 0.83): C.box(f"Sofa_Leg_{sx}{sy}", (0.06, 0.06, 0.08), (sx * 1.0, sy0 + sy, 0.04), mats["wood"], R)
    for i, x in enumerate((-0.60, 0.0, 0.60)):
        C.box(f"Sofa_Seat_{i}", (0.60, 0.72, 0.15), (x, sy0 + 0.36, sz - 0.075), mats["sofa"], R, bevel=0.035, seg=4)
        C.box(f"Sofa_BackCushion_{i}", (0.60, 0.20, 0.48), (x, sy0 + 0.68, sz + 0.24), mats["sofa"], R, bevel=0.045, seg=4, rot=(math.radians(-10), 0, 0))
    C.box("Sofa_Back", (2.2, 0.20, 0.66), (0, sy0 + 0.85, 0.58), mats["sofa"], R, bevel=0.03)
    for sx in (-1, 1): C.box(f"Sofa_Arm_{sx}", (0.22, 0.95, 0.40), (sx * 1.0 + sx * 0.11 - sx * 0.0, sy0 + 0.475, 0.50), mats["sofa"], R, bevel=0.05, seg=4)
    C.box("Pillow_A", (0.42, 0.13, 0.42), (-0.80, sy0 + 0.60, sz + 0.24), mats["pillow1"], R, rot=(math.radians(-15), 0, math.radians(14)), subsurf=2)
    C.box("Pillow_B", (0.40, 0.13, 0.40), (0.78, sy0 + 0.58, sz + 0.23), mats["pillow2"], R, rot=(math.radians(-14), 0, math.radians(-12)), subsurf=2)
    C.box("Throw", (0.52, 0.42, 0.035), (-1.11, sy0 + 0.40, 0.70 + 0.0175), mats["throw"], R, bevel=0.012)    # folded on the left armrest

    # ---------------- armchair: back rail top passes through the measured GRIP point (inside his reach)
    g = L["grip"]; root = bpy.data.objects.new("Armchair_root", None); C.link(root, R)
    root.location = (g.x + 1.18, g.y - 0.12, 0.0)  # itch: armchair moved right, out of the scratch framing; root.rotation_euler = (0, 0, math.radians(90))   # faces +X, back toward the man
    def part(ob): ob.parent = root; return ob
    top = g.z + 0.03
    part(C.box("Chair_Seat", (0.80, 0.80, 0.14), (0, 0, 0.37), mats["chair"], R, bevel=0.03, seg=4))
    part(C.box("Chair_Cushion", (0.64, 0.62, 0.10), (0, -0.05, 0.49), mats["chair_cushion"], R, bevel=0.035, seg=4))
    part(C.box("Chair_Back", (0.80, 0.14, top - 0.30 - 0.02), (0, 0.33, 0.30 + (top - 0.30 - 0.02) / 2), mats["chair"], R, bevel=0.03, seg=4))
    rail = C.cyl("Chair_Rail", 0.03, 0.80, (0, 0.33, g.z), mats["wood_dark"], R, rot=(0, math.radians(90), 0)); part(rail)   # the bar his hand holds
    for sx in (-1, 1):
        part(C.box(f"Chair_Arm_{sx}", (0.12, 0.74, 0.12), (sx * 0.46, -0.02, 0.62), mats["chair"], R, bevel=0.03, seg=4))
        part(C.box(f"Chair_ArmSupport_{sx}", (0.10, 0.10, 0.28), (sx * 0.46, -0.30, 0.45), mats["wood_dark"], R))
        for sy in (-1, 1): part(C.box(f"Chair_Leg_{sx}{sy}", (0.06, 0.06, 0.22), (sx * 0.34, sy * 0.34, 0.11), mats["wood_dark"], R))

    # ---------------- floor lamp, plant, wall pictures
    C.cyl("Lamp_Base", 0.14, 0.025, (1.65, 3.0, 0.0125), mats["metal"], R)
    C.cyl("Lamp_Pole", 0.012, 1.55, (1.65, 3.0, 0.80), mats["metal"], R)
    shade = C.sphere("Lamp_Shade", 0.20, (1.65, 3.0, 1.66), mats["lampshade"], R, scale=(1, 1, 0.9)); shade.visible_shadow = False
    ld = bpy.data.lights.new("Lamp_Light", "POINT"); ld.energy = 22; ld.color = (1.0, 0.82, 0.60); ld.shadow_soft_size = 0.12
    lo = bpy.data.objects.new("Lamp_Light", ld); lo.location = (1.65, 3.0, 1.62); C.link(lo, R)
    C.cyl("Pot", 0.13, 0.26, (-1.85, 3.05, 0.13), mats["pot"], R, r2=0.10)
    for i in range(9):
        a = rnd.uniform(0, 2 * math.pi); r = rnd.uniform(0.02, 0.12); h = rnd.uniform(0.45, 0.95)
        lf = C.sphere(f"Leaf_{i}", 0.11, (-1.85 + r * math.cos(a), 3.05 + r * math.sin(a), 0.26 + h * 0.6), mats["leaf"], R, scale=(0.35, 0.10, 1.0), seg=16, rings=10)
        lf.rotation_euler = (math.radians(rnd.uniform(-25, 25)), math.radians(rnd.uniform(-25, 25)), a)
    for i, (x, w, h, mk) in enumerate(((-0.80, 0.55, 0.70, "art1"), (0.0, 0.70, 0.50, "art2"), (0.80, 0.55, 0.70, "art3"))):
        C.box(f"Frame_{i}", (w + 0.06, 0.03, h + 0.06), (x, RY1 - 0.02, 1.55), mats["wood_dark"], R)
        C.box(f"Picture_{i}", (w, 0.01, h), (x, RY1 - 0.04, 1.55), mats[mk], R)
    C.box("Sidetable", (0.42, 0.42, 0.04), (-1.45, 3.10, 0.52), mats["wood"], R, bevel=0.006)          # beside the sofa's left arm
    for sx in (-1, 1):
        for sy in (-1, 1): C.box(f"Sidetable_Leg_{sx}{sy}", (0.035, 0.035, 0.50), (-1.45 + sx * 0.17, 3.10 + sy * 0.17, 0.25), mats["wood"], R)
    C.cyl("Sidetable_Cup", 0.04, 0.10, (-1.45, 3.10, 0.57), mats["ceramic"], R)

    # ---------------- lights + world (area lights only: no sun, so nothing leaks into the interior sets 40 m away)
    def area(name, loc, tgt, size, energy, color, shape="RECTANGLE", size_y=None):
        l = bpy.data.lights.new(name, "AREA"); l.shape = shape; l.size = size; l.energy = energy; l.color = color
        if size_y: l.size_y = size_y
        o = bpy.data.objects.new(name, l); o.location = loc; o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); C.link(o, R); return o
    area("Window_Light", (RX0 - 0.5, 1.3, 1.5), (0.0, 1.8, 0.9), 1.7, 360, (0.86, 0.93, 1.0), size_y=1.25)   # 1700 -> 620 -> 360: round-2 stills still washed out, face close-up blown (tungtung fix round 3)
    area("Ceiling_Fill", (0.0, 1.4, RH - 0.1), (0.0, 1.8, 0.0), 2.2, 80, (1.0, 0.93, 0.82))   # 160 -> 80 (tungtung fix round 3b)
    area("Front_Fill", (0.3, RY0 + 0.3, 1.9), (0.0, 2.0, 1.0), 2.0, 45, (1.0, 0.96, 0.9))   # 140 -> 45: this dead-on fill was blowing the face close-ups white (tungtung fix round 3b)
    w = bpy.data.worlds.new("World_LivingRoom"); w.use_nodes = True; bpy.context.scene.world = w
    bg = w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (0.60, 0.68, 0.78, 1); bg.inputs["Strength"].default_value = 0.13

    # ---------------- checks
    C.update(); bad = []
    for o in R.objects:
        if o.type != "MESH": continue
        zmin = min((o.matrix_world @ Vector(c)).z for c in o.bound_box)
        if zmin < -0.002 and not o.name.startswith(("Floor", "OutsideSky")): bad.append((o.name, round(zmin, 3)))
    if bad: C.die(f"objects sunk below the floor: {bad}")
    rail_w = rail.matrix_world.translation
    if (rail_w - g).length > 0.20: C.warn("chair rail moved away from template grip point (itch staging, intended)")
    if g.y - 0.12 + 0.40 > C.SOFA_FRONT_Y and (g.x + 0.33) < 1.1: C.warn("armchair may touch the sofa seat - check the stills")
    # store the TRUE grip/wrist from the built rail (layout's g is a placement guess; the rail landed
    # 0.12 m in front of it). Stages 04/05 read these props and aim at the bar that actually exists.
    grip_true = rail_w + Vector((0, 0, 0.03))
    bpy.context.scene["wh3d_grip"] = list(grip_true); bpy.context.scene["wh3d_wrist"] = list(grip_true + Vector((-0.02, 0.0, 0.045)))
    C.log("armchair rail at", tuple(round(c, 3) for c in rail_w), "grip", tuple(round(c, 3) for c in g), "arm length", round(L["arm_len"], 3))
    C.setup_scene(); C.probe(); C.save(C.build_path("02_set.blend"))

def make_materials():
    def noise_bump(m, scale, strength, base_rough=None):
        nt = m.node_tree; b = C.bsdf_of(m)
        tc = nt.nodes.new("ShaderNodeTexCoord"); ns = nt.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = scale
        bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = strength
        nt.links.new(tc.outputs["Object"], ns.inputs["Vector"]); nt.links.new(ns.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    def fabric(name, rgb, bump=0.25, scale=500):
        m = C.new_mat(name, rgb, 0.92, sheen=0.4, sheen_rough=0.5); noise_bump(m, scale, bump); return m
    M = {}
    # planks: brick texture as long boards
    m = C.new_mat("Floor", (0.35, 0.22, 0.13), 0.42); nt = m.node_tree; b = C.bsdf_of(m)
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, 0, 0)
    br = nt.nodes.new("ShaderNodeTexBrick"); br.offset = 0.4; br.inputs["Scale"].default_value = 1.0
    br.inputs["Color1"].default_value = (0.36, 0.23, 0.13, 1); br.inputs["Color2"].default_value = (0.29, 0.18, 0.10, 1); br.inputs["Mortar"].default_value = (0.05, 0.03, 0.02, 1)
    br.inputs["Mortar Size"].default_value = 0.004; br.inputs["Brick Width"].default_value = 1.6; br.inputs["Row Height"].default_value = 0.16; br.inputs["Bias"].default_value = 0.0
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.2
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], br.inputs["Vector"])
    nt.links.new(br.outputs["Color"], b.inputs["Base Color"]); nt.links.new(br.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    C.setp(b, coat=0.25, coat_rough=0.25); M["floor"] = m
    M["wall"] = C.new_mat("Wall", (0.86, 0.80, 0.70), 0.9); noise_bump(M["wall"], 120, 0.05)
    M["paint"] = C.new_mat("Paint", (0.9, 0.88, 0.84), 0.85); M["white"] = C.new_mat("WhitePaint", (0.88, 0.87, 0.84), 0.5)
    m = C.new_mat("Sky", (1, 1, 1), 1.0); C.setp(C.bsdf_of(m), emit=(0.75, 0.86, 1.0), emit_str=5.0); M["sky"] = m
    M["curtain"] = fabric("Curtain", (0.80, 0.76, 0.68), 0.1, 80)
    M["wood"] = C.new_mat("Wood", (0.40, 0.26, 0.15), 0.38, coat=0.2); noise_bump(M["wood"], 60, 0.08)
    M["wood_dark"] = C.new_mat("WoodDark", (0.17, 0.10, 0.06), 0.4, coat=0.2)
    M["sofa"] = fabric("Sofa", (0.22, 0.30, 0.34), 0.3, 700)
    M["chair"] = fabric("Chair", (0.62, 0.36, 0.22), 0.3, 700); M["chair_cushion"] = fabric("ChairCushion", (0.66, 0.40, 0.25), 0.3, 700)
    M["pillow1"] = fabric("Pillow1", (0.80, 0.62, 0.30), 0.3, 800); M["pillow2"] = fabric("Pillow2", (0.55, 0.62, 0.48), 0.3, 800)
    M["throw"] = fabric("Throw", (0.72, 0.70, 0.64), 0.5, 300)
    M["rug"] = fabric("Rug", (0.78, 0.70, 0.58), 0.6, 300); M["rug_border"] = fabric("RugBorder", (0.16, 0.30, 0.32), 0.5, 300)
    M["book1"] = C.new_mat("Book1", (0.45, 0.10, 0.10), 0.6); M["book2"] = C.new_mat("Book2", (0.12, 0.22, 0.34), 0.6)
    M["ceramic"] = C.new_mat("Ceramic", (0.88, 0.86, 0.80), 0.18, coat=0.4); M["plastic"] = C.new_mat("Plastic", (0.05, 0.05, 0.06), 0.35)
    M["metal"] = C.new_mat("Metal", (0.12, 0.12, 0.13), 0.35, metal=1.0)
    m = C.new_mat("Lampshade", (1, 0.9, 0.7), 0.8); C.setp(C.bsdf_of(m), emit=(1.0, 0.80, 0.52), emit_str=3.0); M["lampshade"] = m
    M["pot"] = C.new_mat("Pot", (0.55, 0.30, 0.20), 0.7); M["leaf"] = C.new_mat("Leaf", (0.10, 0.28, 0.10), 0.5, sss=0.2)
    for nm, (c1, c2) in {"art1": ((0.86, 0.56, 0.30), (0.20, 0.32, 0.45)), "art2": ((0.92, 0.88, 0.78), (0.35, 0.50, 0.42)), "art3": ((0.30, 0.42, 0.55), (0.92, 0.70, 0.45))}.items():
        m = C.new_mat(nm, c1, 0.6); nt = m.node_tree; b = C.bsdf_of(m)
        tc = nt.nodes.new("ShaderNodeTexCoord"); gr = nt.nodes.new("ShaderNodeTexGradient"); gr.gradient_type = "SPHERICAL"
        ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].color = (*c1, 1); ramp.color_ramp.elements[1].color = (*c2, 1)
        nt.links.new(tc.outputs["Generated"], gr.inputs["Vector"]); nt.links.new(gr.outputs["Fac"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
        M[nm] = m
    return M

C.stage("02 living-room set", main)
