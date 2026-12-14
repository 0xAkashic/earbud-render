# =====================================================================================
#  STAGE 01  -  the one NEW character: MPFB2 man, early 30s, average build, short dark hair, light stubble,
#               maroon "Why & How 3D" tee (front print only), dark shorts, barefoot.
#  Run:  blender -b --factory-startup --python 01_character.py
#  Needs: tex/tee_diffuse.png (stage 00), MPFB2 extension + system assets pack.
#  Out:   build/01_character.blend   build/measures.json
#  (no Mom / Kid / Pins - a brand new human is built from scratch)
# =====================================================================================
import os, sys, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
import bpy, bmesh
from mathutils import Vector

# ---- the look (edit here, rebuild) ---------------------------------------------------------------
PHENO = {"gender": 1.0, "age": 0.52, "muscle": 0.48, "weight": 0.46, "height": 0.48, "proportions": 0.55,
         "race": {"caucasian": 0.10, "asian": 0.80, "african": 0.10}}      # South-Asian man, late 20s
SKIN = os.environ.get("WH3D_SKIN", "young_asian_male")                  # must match the race weights above
SUIT = "male_casualsuit06"                                                  # tee + bottoms, same asset the pack's kid used
HAIR_CANDIDATES = ["short02", "short01", "short03", "short04"]
BROW_CANDIDATES = ["eyebrow001", "eyebrow010"]
SHORTS_ABOVE_KNEE = 0.06       # bottoms are cut this far above the knee (m); set None to keep the full-length bottoms
HAIR_RGB = (0.020, 0.015, 0.012)
TARGETS = [{"target": "head-oval", "value": 0.15}, {"target": "r-cheek-bones-incr", "value": 0.15}, {"target": "l-cheek-bones-incr", "value": 0.15}]

def main():
    tex = os.path.join(C.TEX_DIR, "tee_diffuse.png")
    if not os.path.exists(tex): C.die(f"{tex} missing - run 00_paint_tee.py first")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    C.mpfb_enable(); C.mpfb_data_dir()
    from bl_ext.blender_org.mpfb.services.humanservice import HumanService
    from bl_ext.blender_org.mpfb.services.faceservice import FaceService
    hair = C.pick_asset("hair", HAIR_CANDIDATES); brows = C.pick_asset("eyebrows", BROW_CANDIDATES)
    for kind, nm, ext in (("clothes", SUIT, "mhclo"), ("skins", SKIN, "mhmat"), ("eyes", "high-poly", "mhclo"),
                          ("eyelashes", "eyelashes01", "mhclo"), ("teeth", "teeth_base", "mhclo"), ("tongue", "tongue01", "mhclo")):
        if not C.asset_exists(kind, nm, ext): C.die(f"MPFB asset missing: {kind}/{nm}/{nm}.{ext} - install the MPFB system assets pack")
    C.log("assets: hair", hair, "| brows", brows, "| suit", SUIT, "| skin", SKIN)

    info = HumanService._create_default_human_info_dict()
    info["phenotype"].update(PHENO); info["targets"] = TARGETS; info["rig"] = "default"
    info["eyes"] = "high-poly/high-poly.mhclo"; info["eyebrows"] = f"{brows}/{brows}.mhclo"
    info["eyelashes"] = "eyelashes01/eyelashes01.mhclo"; info["teeth"] = "teeth_base/teeth_base.mhclo"
    info["tongue"] = "tongue01/tongue01.mhclo"; info["hair"] = f"{hair}/{hair}.mhclo"
    info["clothes"] = [f"{SUIT}/{SUIT}.mhclo"]                      # NO shoes: he is barefoot at home
    info["skin_mhmat"] = f"{SKIN}/{SKIN}.mhmat"; info["skin_material_type"] = "ENHANCED_SSS"
    st = HumanService.get_default_deserialization_settings(); st["scale"] = 0.1
    before = set(bpy.data.objects)
    body = HumanService.deserialize_from_dict(info, st)
    new = [o for o in bpy.data.objects if o not in before]
    arm = next((o for o in new if o.type == "ARMATURE"), None)
    if arm is None or body is None: C.die("MPFB did not create a rig/body")
    arm.name = "Man_rig"; body.name = "Man_body"
    arm.location = (0, 0, 0); C.update()

    # ---- our tee texture on the garment only (explicit image, never the factory logo map)
    img = bpy.data.images.load(tex, check_existing=True); applied = 0
    for o in new:
        if o.type == "MESH" and SUIT in o.name.lower():
            for sl in o.material_slots:
                m = sl.material
                if m and m.node_tree:
                    for n in m.node_tree.nodes:
                        if n.type == "TEX_IMAGE" and n.image and "diffuse" in (n.image.filepath or n.image.name).lower():
                            n.image = img; applied += 1
    if not applied: C.die("could not find the garment's diffuse texture node to replace - the tee would show the factory texture")
    C.log("tee texture applied on", applied, "node(s)")

    garment = next(o for o in new if o.type == "MESH" and SUIT in o.name.lower())
    # ---- shorts: remove the part of the bottoms below the knee (rest pose = legs vertical)
    if SHORTS_ABOVE_KNEE is not None:
        knee_z = (arm.matrix_world @ arm.pose.bones["lowerleg01.L"].head).z; cut = knee_z + SHORTS_ABOVE_KNEE
        if garment.data.shape_keys: C.warn("garment has shape keys - skipping the shorts cut (bottoms stay full length)")
        else:
            bm = bmesh.new(); bm.from_mesh(garment.data); mw = garment.matrix_world
            kill = [f for f in bm.faces if all((mw @ v.co).z < cut for v in f.verts)]
            bmesh.ops.delete(bm, geom=kill, context="FACES")
            loose = [v for v in bm.verts if not v.link_faces]; bmesh.ops.delete(bm, geom=loose, context="VERTS")
            bm.to_mesh(garment.data); bm.free(); garment.data.update()
            sm = garment.modifiers.new("Hem", "SOLIDIFY"); sm.thickness = 0.004; sm.offset = 0.0
            C.log(f"shorts: removed {len(kill)} faces below z={cut:.3f} (knee {knee_z:.3f})")
    dm = garment.modifiers.new("ClothOut", "DISPLACE"); dm.strength = 0.006; dm.mid_level = 0.0     # no skin poke-through

    # ---- FIX (tungtung, 2026-11-30): the MPFB delete-mask matches the FULL-LENGTH suit, but the
    # garment was just cut to shorts — unpatched, the mask hides the whole legs and only the
    # shins/feet render (gate stills: floating body). Unmask every body vertex below the hem,
    # then prove the thigh band has real faces in the evaluated mesh.
    if SHORTS_ABOVE_KNEE is not None and not garment.data.shape_keys:
        cut_z = (arm.matrix_world @ arm.pose.bones["lowerleg01.L"].head).z + SHORTS_ABOVE_KNEE
        fixed = 0
        for mod in body.modifiers:
            if mod.type == "MASK" and "Delete" in mod.name and mod.vertex_group:
                vg = body.vertex_groups.get(mod.vertex_group)
                if vg is None: continue
                bw = body.matrix_world
                drop = [v.index for v in body.data.vertices if (bw @ v.co).z < cut_z - 0.01]
                if drop: vg.remove(drop); fixed = len(drop)
                C.log(f"leg-mask fix: unmasked {fixed} body verts below hem z={cut_z - 0.01:.3f} in group '{vg.name}'")
        if not fixed: C.die("leg-mask fix found no Delete-mask verts to unmask - legs would stay invisible")
        dg = bpy.context.evaluated_depsgraph_get(); ev = body.evaluated_get(dg); me = ev.to_mesh()
        band = sum(1 for p in me.polygons if cut_z - 0.30 < (ev.matrix_world @ p.center).z < cut_z - 0.03)
        ev.to_mesh_clear()
        C.log(f"leg-mask check: {band} evaluated faces in the thigh band below the hem")
        if band < 200: C.die(f"leg-mask check FAILED: only {band} faces in the thigh band - legs still hidden")

    # ---- skin matte (pack rule) + dark hair/brows
    def matte(nt):
        for _, b in C.find_principled(nt):
            b.inputs["Roughness"].default_value = max(b.inputs["Roughness"].default_value, 0.5)
            for nm in ("Coat Weight", "Clearcoat"):
                if nm in b.inputs: b.inputs[nm].default_value = 0.0
    for sl in body.material_slots:
        if sl.material and sl.material.node_tree: matte(sl.material.node_tree)
    for o in new:
        if o.type == "MESH" and (hair in o.name.lower() or brows in o.name.lower() or "eyebrow" in o.name.lower()):
            for sl in o.material_slots:
                if sl.material and sl.material.node_tree:
                    for nt, b in C.find_principled(sl.material.node_tree): C.mix_into_base(nt, b, HAIR_RGB, fac=0.88)
            C.log("dark tint on", o.name)

    # ---- every face unit we will animate must exist as a shape key
    FaceService.set_expression(body, {u: 0.01 for u in C.FACE_UNITS})
    keys = body.data.shape_keys.key_blocks
    miss = [u for u in C.FACE_UNITS if "!ex-" + u not in keys]
    if miss: C.warn("face units not created (they will be ignored):", miss)
    for k in keys:
        if k.name.startswith("!ex-"): k.value = 0.0

    add_stubble(arm, body)

    # ---- measurements for the layout (rest pose, armature at the origin)
    P = arm.pose.bones; W = arm.matrix_world
    wp = lambda v: tuple(round(c, 5) for c in (W @ v))
    hipL, hipR = W @ P["upperleg01.L"].head, W @ P["upperleg01.R"].head
    ank = W @ P["lowerleg02.L"].tail
    M = {"hip0": [round(c, 5) for c in (hipL + hipR) / 2], "thigh": round((P["upperleg01.L"].head - P["lowerleg01.L"].head).length, 5),
         "shin": round((P["lowerleg01.L"].head - P["lowerleg02.L"].tail).length, 5), "ankle": [round(c, 5) for c in ank],
         "shoulderL": list(wp(P["upperarm01.L"].head)),
         "arm_a": round(P["upperarm01.L"].length + P["upperarm02.L"].length, 5), "arm_b": round(P["lowerarm01.L"].length + P["lowerarm02.L"].length, 5),
         "height": round(body.dimensions.z, 4), "head_z": round((W @ P["head"].head).z, 4)}
    with open(C.build_path("measures.json"), "w") as fh: json.dump(M, fh, indent=1)
    C.log("measures:", M)
    if not (1.55 < M["height"] < 2.0): C.die(f"body height {M['height']} m looks wrong (shape keys lost? never zero the $md- keys)")
    if M["arm_a"] + M["arm_b"] > 0.62: C.warn("arm longer than expected - check rig scale")

    # ---- every garment/hair/eye part must follow the rig
    loose = [o.name for o in new if o.type == "MESH" and not o.parent]
    if loose: C.die("meshes not parented to the rig (they would float away): " + ", ".join(loose))

    sc = C.setup_scene(); C.probe(sc, expect_frames=True)
    C.save(C.build_path("01_character.blend"))
    print("CHARACTER OK Man_rig Man_body height", M["height"])

def add_stubble(arm, body):
    """light stubble: a 'stubble' vertex group on the lower face (from rest-pose positions) drives a dark speckle in the skin shader"""
    W = body.matrix_world; P = arm.pose.bones
    eye = (arm.matrix_world @ P["eye.L"].head + arm.matrix_world @ P["eye.R"].head) / 2
    vg = body.vertex_groups.new(name="stubble"); n = 0
    for v in body.data.vertices:
        p = W @ v.co; dz = p.z - eye.z; ax = abs(p.x - eye.x)
        if p.y > eye.y + 0.012 or dz > -0.040 or dz < -0.175 or ax > 0.100: continue          # front of the face, below the eyes, above the neck
        w = C.smooth((dz + 0.175) / 0.045) * (1 - C.smooth((dz + 0.062) / 0.028)) * (1 - C.smooth((ax - 0.070) / 0.030))
        if ax < 0.030 and -0.108 < dz < -0.086: w *= 0.0                                       # keep the lips clean
        if ax < 0.016 and dz > -0.075: w *= 0.0                                                # nose
        if w > 0.01: vg.add([v.index], w, "REPLACE"); n += 1
    C.log("stubble vertex group:", n, "vertices")
    if n < 200: C.warn("stubble group is small - head proportions differ; tune the dz/ax limits in add_stubble()")
    done = 0
    for sl in body.material_slots:
        if not (sl.material and sl.material.node_tree): continue
        for nt, b in C.find_principled(sl.material.node_tree):
            att = nt.nodes.new("ShaderNodeAttribute"); att.attribute_type = "GEOMETRY"; att.attribute_name = "stubble"
            tc = nt.nodes.new("ShaderNodeTexCoord"); ns = nt.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 1100
            ns.inputs["Detail"].default_value = 2.0
            nt.links.new(tc.outputs["UV"], ns.inputs["Vector"])
            mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.42; mr.inputs["From Max"].default_value = 0.62
            nt.links.new(ns.outputs["Fac"], mr.inputs["Value"])
            mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 0.55
            m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY"
            nt.links.new(att.outputs["Fac"], m2.inputs[0]); nt.links.new(mr.outputs["Result"], m2.inputs[1])
            nt.links.new(m2.outputs[0], mul.inputs[0])
            C.mix_into_base(nt, b, (0.045, 0.035, 0.03), fac_socket=mul.outputs[0]); done += 1
    if not done: C.warn("no Principled BSDF found in the skin material - stubble not applied")

C.stage("01 character", main)
