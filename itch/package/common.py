# =====================================================================================
#  Why & How 3D  -  "Why You See Stars When You Stand Up Too Fast"
#  common.py : the ONE shared helper module. Every stage script imports this file.
#
#  Locked format (house rules): 720x1280, 30 fps, Cycles 16 samples, OIDN denoise ON, Blender 5.2.
#  Rules baked into this module:
#    * hard stop with a clear message on failure (die)            -> house rule 13
#    * cross-platform path discovery, no Windows-only paths       -> house rule 13
#    * probe line  SETUP OK CYCLES 16 DENOISE True 720 1280 FPS 30  -> house rule 11
#    * pack every texture into the .blend, verify zero unpacked   -> house rule 11
#    * frame count comes from the FINAL voice: 41.385 s -> 1242 frames + 45 tail = 1287 -> rule 12
# =====================================================================================
import os, sys, math, json, glob, wave, traceback, bisect

try:                                   # pure-python helpers (paths, timing) also work outside Blender
    import bpy, bmesh
    from mathutils import Vector, Matrix, Quaternion, noise
    HAVE_BPY = True
except ImportError:                    # pragma: no cover
    HAVE_BPY = False

# ------------------------------------------------------------------ locked format + timing
FPS, RES_X, RES_Y, SAMPLES = 30, 720, 1280, 16
VOICE_SECONDS = 52.846                 # voice/vo_60s_sabbir.mp3, MEASURED ffprobe 52.845688
VOICE_FRAMES = 1586                    # ceil(52.846*30)
TAIL_FRAMES = 45                       # settle tail, no narration
TOTAL_FRAMES = VOICE_FRAMES + TAIL_FRAMES          # 1631
assert TOTAL_FRAMES == 1631

# narration windows from VIDEO-PLAN.md (animation must match exactly)
LINES = {  # 9 sentences, silencedetect (-35dB d=0.18) long pauses on vo_60s_sabbir.mp3, cuts at silence midpoints
    "S1": (1, 123),    "S2": (124, 320),  "S3": (321, 442),
    "S4": (443, 629),  "S5": (630, 772),  "S6": (773, 983),
    "S7": (984, 1129), "S8": (1130, 1385), "S9": (1386, 1586),
    "TAIL": (1587, 1631),
}

# Ten shots. Cuts sit in the silent gaps between narration lines; every frame 1..1287 belongs to one shot.
#   kind: ext = living room / man, int = real-anatomy interior
#   key : the frame the gate still is rendered at (named gate_<frame>.png)
SHOTS = [
    dict(n=1,  name="hook_scratch",      line="S1",   f0=1,    f1=123,  key=70,   kind="ext", area=None),
    dict(n=2,  name="relief_face",       line="S2",   f0=124,  f1=220,  key=175,  kind="ext", area=None),
    dict(n=3,  name="arm_contact_macro", line="S2",   f0=221,  f1=320,  key=275,  kind="ext", area=None),
    dict(n=4,  name="skin_nerve_signal", line="S3",   f0=321,  f1=442,  key=390,  kind="int", area="skin"),
    dict(n=5,  name="brain_signal_in",   line="S4",   f0=443,  f1=540,  key=500,  kind="int", area="brain"),
    dict(n=6,  name="brain_serotonin",   line="S4",   f0=541,  f1=629,  key=590,  kind="int", area="brain"),
    dict(n=7,  name="cord_descend",      line="S5",   f0=630,  f1=705,  key=675,  kind="int", area="cord"),
    dict(n=8,  name="cord_wrong_path",   line="S5",   f0=706,  f1=772,  key=745,  kind="int", area="cord"),
    dict(n=9,  name="neurons_wake",      line="S6",   f0=773,  f1=880,  key=835,  kind="int", area="cord"),
    dict(n=10, name="neurons_firing",    line="S6",   f0=881,  f1=983,  key=940,  kind="int", area="cord"),
    dict(n=11, name="worse_face",        line="S7",   f0=984,  f1=1060, key=1025, kind="ext", area=None),
    dict(n=12, name="scratch_harder",    line="S7",   f0=1061, f1=1129, key=1100, kind="ext", area=None),
    dict(n=13, name="cycle_scratch_fast",line="S8",   f0=1130, f1=1200, key=1170, kind="ext", area=None),
    dict(n=14, name="cycle_cord_loop",   line="S8",   f0=1201, f1=1270, key=1240, kind="int", area="cord"),
    dict(n=15, name="cycle_skin_beads",  line="S8",   f0=1271, f1=1330, key=1305, kind="int", area="skin"),
    dict(n=16, name="cycle_brain_more",  line="S8",   f0=1331, f1=1385, key=1360, kind="int", area="brain"),
    dict(n=17, name="exhausted_stop",    line="S9",   f0=1386, f1=1460, key=1430, kind="ext", area=None),
    dict(n=18, name="cord_blocked",      line="S9",   f0=1461, f1=1540, key=1505, kind="int", area="cord"),
    dict(n=19, name="tired_look",        line="S9",   f0=1541, f1=1586, key=1570, kind="ext", area=None),
    dict(n=20, name="settle_tail",       line="TAIL", f0=1587, f1=1631, key=1615, kind="ext", area=None),
]
EXTRA_STILLS = []       # optional extra gate still (settle tail)

# interior sets live far from the living room so lights never leak between them
INT_ORIGIN = {"skin": (40.0, 0, 0), "brain": (60.0, 0, 0), "cord": (80.0, 0, 0)}

# ------------------------------------------------------------------ paths (cross-platform, overridable)
ROOT = os.path.dirname(os.path.abspath(__file__))
def _env_path(name, default): return os.path.abspath(os.environ.get(name, default))
BUILD     = _env_path("WH3D_BUILD",  os.path.join(ROOT, "build"))
TEX_DIR   = _env_path("WH3D_TEX",    os.path.join(ROOT, "tex"))
ASSET_DIR = _env_path("WH3D_ASSETS", os.path.join(ROOT, "assets"))        # optional real anatomy models
GATE_DIR  = _env_path("WH3D_GATE",   os.path.join(ROOT, "gate_stills"))
FRAME_DIR = _env_path("WH3D_FRAMES", os.path.join(ROOT, "frames"))
VOICE_WAV = _env_path("WH3D_VOICE",  os.path.join(ROOT, "..", "voice", "vo_60s_sabbir.mp3"))
def build_path(name): os.makedirs(BUILD, exist_ok=True); return os.path.join(BUILD, name)

# ------------------------------------------------------------------ logging / failure
def log(*a): print("[WH3D]", *a, flush=True)
def warn(*a): print("[WH3D] WARNING:", *a, flush=True)
def die(msg, code=2):
    print("\n[WH3D] FATAL:", msg, "\n[WH3D] Stage stopped. Fix the problem above and re-run this stage.\n", flush=True)
    sys.exit(code)
def stage(title, fn):
    """run a stage main(); any exception becomes a hard stop with traceback + clear message"""
    log("=" * 70); log("STAGE:", title)
    try: fn()
    except SystemExit: raise
    except Exception:
        traceback.print_exc(); die(f"unhandled error in stage '{title}' (traceback above)", 1)
    log("STAGE DONE:", title)
def script_args(): return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

# ------------------------------------------------------------------ voice
def check_voice(required=False):
    """the FINAL voice decides the frame count (house rule 12). Verify vo.wav if it is present."""
    if not os.path.exists(VOICE_WAV):
        msg = f"voice file not found at {VOICE_WAV} (set WH3D_VOICE or copy vo.wav to ./voice/)"
        if required: die(msg)
        warn(msg + " - timing uses the plan's measured 52.846 s; verify before final render"); return None
    if VOICE_WAV.lower().endswith(".wav"):
        with wave.open(VOICE_WAV, "rb") as w: dur = w.getnframes() / float(w.getframerate())
    else:
        import subprocess
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", VOICE_WAV],
                             capture_output=True, text=True)
        if out.returncode != 0: die(f"ffprobe could not read voice file {VOICE_WAV}: {out.stderr.strip()}")
        dur = float(out.stdout.strip())
    frames = math.ceil(dur * FPS)
    if abs(dur - VOICE_SECONDS) > 0.02:
        die(f"vo.wav is {dur:.3f} s ({frames} frames) but the plan is locked to {VOICE_SECONDS} s ({VOICE_FRAMES}). "
            "The voice changed: re-time the plan table (LINES/SHOTS in common.py) to the NEW final voice first.")
    log(f"voice OK: {dur:.3f} s -> {frames} frames (+{TAIL_FRAMES} tail = {TOTAL_FRAMES})"); return dur

# ------------------------------------------------------------------ MPFB discovery
MPFB_MODULE = "bl_ext.blender_org.mpfb"
def mpfb_data_dir():
    """find MPFB's user data dir (clothes/hair/skins...) on Linux, macOS or Windows; WH3D_MPFB_DATA overrides"""
    env = os.environ.get("WH3D_MPFB_DATA")
    if env and os.path.isdir(env): return env
    cands = []
    if HAVE_BPY:
        try: cands.append(bpy.utils.extension_path_user(MPFB_MODULE, path="data", create=False))
        except Exception: pass
        try: cands.append(os.path.join(bpy.utils.resource_path("USER"), "extensions", ".user", "blender_org", "mpfb", "data"))
        except Exception: pass
    home = os.path.expanduser("~")
    for pat in (os.path.join(home, ".config", "blender", "*", "extensions", ".user", "blender_org", "mpfb", "data"),
                os.path.join(home, "Library", "Application Support", "Blender", "*", "extensions", ".user", "blender_org", "mpfb", "data"),
                os.path.join(os.environ.get("APPDATA", "~nowhere"), "Blender Foundation", "Blender", "*", "extensions", ".user", "blender_org", "mpfb", "data")):
        cands += sorted(glob.glob(pat), reverse=True)
    for c in cands:
        if c and os.path.isdir(c): return c
    die("MPFB data folder not found. Install the 'MPFB' extension in Blender 5.2 AND its system assets pack "
        "(Blender > Edit > Preferences > Extensions; MPFB panel > Assets > Install asset pack). "
        "Or point WH3D_MPFB_DATA at the folder that contains clothes/, hair/, skins/.")
def mpfb_enable():
    import addon_utils, importlib
    addon_utils.enable(MPFB_MODULE, default_set=True)
    try: importlib.import_module(MPFB_MODULE)
    except Exception as e: die(f"MPFB2 could not be loaded ({e}). Install the MPFB extension for Blender 5.2 first.")
def asset_exists(kind, name, ext="mhclo"):
    return os.path.exists(os.path.join(mpfb_data_dir(), kind, name, f"{name}.{ext}"))
def pick_asset(kind, candidates, ext="mhclo"):
    for n in candidates:
        if asset_exists(kind, n, ext): return n
    die(f"none of the MPFB {kind} assets {candidates} are installed (looked in {mpfb_data_dir()}/{kind}). Install the MPFB system assets pack.")

# =====================================================================================
#  everything below needs Blender
# =====================================================================================
if HAVE_BPY:
    X = Vector((1, 0, 0)); Y = Vector((0, 1, 0)); Z = Vector((0, 0, 1))
    V3 = lambda a: Vector(a)

# ------------------------------------------------------------------ scene / probe / pack / save
def setup_scene(sc=None):
    """the locked render setup. 720x1280, 30 fps, Cycles 16 samples, OIDN denoise, frames 1..1287"""
    sc = sc or bpy.context.scene
    r = sc.render
    r.engine = "CYCLES"; r.resolution_x = RES_X; r.resolution_y = RES_Y; r.resolution_percentage = 100
    r.fps = FPS; r.fps_base = 1.0
    sc.frame_start = 1; sc.frame_end = TOTAL_FRAMES
    c = sc.cycles; c.samples = SAMPLES; c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"; c.max_bounces = 6
    try: c.use_adaptive_sampling = False          # exactly 16 samples per pixel, predictable
    except Exception: pass
    sc.view_settings.exposure = -0.7   # fix round 1: gate stills washed/blown at 0.0
    try: sc.view_settings.view_transform = "Khronos PBR Neutral"
    except Exception: warn("Khronos PBR Neutral view transform not available; leaving default")
    r.image_settings.file_format = "PNG"; r.image_settings.color_mode = "RGB"
    r.use_motion_blur = True; r.motion_blur_shutter = 0.4
    gpu = os.environ.get("WH3D_GPU", "").upper()        # optional: CUDA / OPTIX / HIP / METAL / ONEAPI
    if gpu:
        try:
            pr = bpy.context.preferences.addons["cycles"].preferences
            pr.compute_device_type = gpu; pr.get_devices()
            for d in pr.devices: d.use = True
            c.device = "GPU"; log("GPU rendering:", gpu)
        except Exception as e: warn("GPU setup failed, staying on CPU:", e)
    return sc

def probe(sc=None, expect_frames=True):
    """house-rule probe. prints exactly:  SETUP OK CYCLES 16 DENOISE True 720 1280 FPS 30  (or hard-stops)"""
    sc = sc or bpy.context.scene; r = sc.render; c = sc.cycles; bad = []
    if r.engine != "CYCLES": bad.append(f"engine {r.engine} != CYCLES")
    if c.samples != SAMPLES: bad.append(f"samples {c.samples} != {SAMPLES}")
    if not c.use_denoising: bad.append("denoise is OFF")
    if (r.resolution_x, r.resolution_y, r.resolution_percentage) != (RES_X, RES_Y, 100): bad.append(f"resolution {r.resolution_x}x{r.resolution_y}@{r.resolution_percentage}%")
    if r.fps != FPS or abs(r.fps_base - 1.0) > 1e-6: bad.append(f"fps {r.fps}/{r.fps_base}")
    if expect_frames and (sc.frame_start, sc.frame_end) != (1, TOTAL_FRAMES): bad.append(f"frame range {sc.frame_start}-{sc.frame_end} != 1-{TOTAL_FRAMES}")
    if bad: die("probe FAILED: " + "; ".join(bad))
    print(f"SETUP OK {r.engine} {c.samples} DENOISE {c.use_denoising} {r.resolution_x} {r.resolution_y} FPS {r.fps}", flush=True)
    print(f"FRAMES {sc.frame_start} {sc.frame_end}  (voice {VOICE_FRAMES} + tail {TAIL_FRAMES} = {TOTAL_FRAMES})", flush=True)

def unpacked_images():
    return [im.filepath or im.name for im in bpy.data.images
            if im.source in {"FILE", "SEQUENCE", "MOVIE", "TILED"} and not im.packed_file]
def pack_all():
    """pack EVERY image into the .blend (unpacked textures render MAGENTA on other machines)"""
    for im in bpy.data.images:
        if im.source == "FILE" and not im.packed_file:
            p = bpy.path.abspath(im.filepath)
            if not os.path.exists(p): die(f"texture file missing, cannot pack: {im.name} -> {p}")
            im.pack()
        elif im.source == "GENERATED" and not im.packed_file and im.name not in {"Render Result", "Viewer Node"}:
            try: im.pack()
            except Exception: pass
    left = unpacked_images()
    if left: die("unpacked textures remain: " + ", ".join(left))
    n = sum(1 for im in bpy.data.images if im.packed_file)
    log(f"textures packed: {n} packed, 0 unpacked")
def save(path, pack=True):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if pack: pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    log("saved", path)
def open_blend(path):
    if not os.path.exists(path): die(f"input .blend not found: {path}  (run the previous stage first)")
    bpy.ops.wm.open_mainfile(filepath=path); log("opened", path)

class interp:
    """with interp('CONSTANT'): ... keyframes inserted inside use that interpolation (works on every Blender version)"""
    def __init__(self, kind): self.kind = kind
    def __enter__(self):
        e = bpy.context.preferences.edit; self.old = e.keyframe_new_interpolation_type; e.keyframe_new_interpolation_type = self.kind
    def __exit__(self, *a): bpy.context.preferences.edit.keyframe_new_interpolation_type = self.old

def smooth(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)
def lerp(a, b, k): return a + (b - a) * k
def Rz(deg): return Matrix.Rotation(math.radians(deg), 3, Z)
def update(): bpy.context.view_layer.update()

# ------------------------------------------------------------------ collections / objects / materials
def collection(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c)
    return c
def link(ob, coll=None):
    (coll or bpy.context.scene.collection).objects.link(ob); return ob

def new_mat(name, base=(0.8, 0.8, 0.8), rough=0.5, **kw):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True                         # deprecated in 5.x but harmless; node tree is guaranteed
    except Exception: pass
    if m.node_tree is None: die(f"material {name} has no node tree on this Blender build")
    b = bsdf_of(m); setp(b, base=base, rough=rough, **kw); return m
def bsdf_of(m): return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
_PR = {"base": ("Base Color",), "rough": ("Roughness",), "metal": ("Metallic",), "ior": ("IOR",),
       "spec": ("Specular IOR Level", "Specular"), "trans": ("Transmission Weight", "Transmission"),
       "coat": ("Coat Weight", "Clearcoat"), "coat_rough": ("Coat Roughness", "Clearcoat Roughness"),
       "sss": ("Subsurface Weight", "Subsurface"), "sss_rad": ("Subsurface Radius",), "sss_scale": ("Subsurface Scale",),
       "emit": ("Emission Color", "Emission"), "emit_str": ("Emission Strength",), "alpha": ("Alpha",),
       "sheen": ("Sheen Weight", "Sheen"), "sheen_rough": ("Sheen Roughness",)}
def setp(b, **kw):
    for k, v in kw.items():
        for nm in _PR[k]:
            s = b.inputs.get(nm)
            if s is None: continue
            val = v
            if hasattr(s.default_value, "__len__") and len(s.default_value) == 4 and hasattr(v, "__len__") and len(v) == 3: val = (*v, 1.0)
            s.default_value = val; break
        else: warn("principled input not found for", k)
def nodes_of(m): return m.node_tree.nodes, m.node_tree.links
def node(nt, kind, name=None, loc=(0, 0), **props):
    n = nt.nodes.new(kind)
    if name: n.name = name; n.label = name
    n.location = loc
    for k, v in props.items(): setattr(n, k, v)
    return n
def find_principled(nt, out=None):
    """every Principled BSDF in a node tree, descending into node groups (MPFB skins use groups)"""
    out = [] if out is None else out
    for n in nt.nodes:
        if n.type == "BSDF_PRINCIPLED": out.append((nt, n))
        elif n.type == "GROUP" and n.node_tree: find_principled(n.node_tree, out)
    return out
def mix_into_base(nt, bsdf, color, fac_socket=None, fac=1.0):
    """insert a Mix(RGBA) in front of Base Color:  base = mix(old_base, color, fac)  (fac_socket overrides fac)"""
    inp = bsdf.inputs["Base Color"]; mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MIX"
    if inp.links:
        src = inp.links[0].from_socket; nt.links.new(src, mix.inputs[6])
    else: mix.inputs[6].default_value = inp.default_value[:]
    mix.inputs[7].default_value = (*color[:3], 1.0)
    if fac_socket is not None: nt.links.new(fac_socket, mix.inputs[0])
    else: mix.inputs[0].default_value = fac
    nt.links.new(mix.outputs[2], inp); return mix

def assign(ob, mat):
    if ob.data and hasattr(ob.data, "materials"):
        if ob.data.materials: ob.data.materials[0] = mat
        else: ob.data.materials.append(mat)
    return ob

def _obj(name, bm, loc, mat, coll, smooth_=False, rot=(0, 0, 0)):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if smooth_: me.shade_smooth()
    ob = bpy.data.objects.new(name, me); ob.location = loc; ob.rotation_euler = rot; link(ob, coll)
    if mat: me.materials.append(mat)
    return ob
def box(name, size, loc, mat=None, coll=None, bevel=0.0, rot=(0, 0, 0), seg=3, subsurf=0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    ob = _obj(name, bm, loc, mat, coll, rot=rot)
    if bevel > 0:
        md = ob.modifiers.new("Bevel", "BEVEL"); md.width = bevel; md.segments = seg; md.limit_method = "ANGLE"
        ob.data.shade_smooth()
    if subsurf:
        md = ob.modifiers.new("Sub", "SUBSURF"); md.levels = subsurf; md.render_levels = subsurf; ob.data.shade_smooth()
    return ob
def cyl(name, r, h, loc, mat=None, coll=None, rot=(0, 0, 0), seg=28, r2=None):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    return _obj(name, bm, loc, mat, coll, True, rot)
def sphere(name, r, loc, mat=None, coll=None, scale=(1, 1, 1), seg=32, rings=16):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    bmesh.ops.scale(bm, vec=Vector(scale), verts=bm.verts)
    return _obj(name, bm, loc, mat, coll, True)
def mesh_obj(name, verts, faces, loc=(0, 0, 0), mat=None, coll=None, smooth_=True):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); me.update()
    if smooth_: me.shade_smooth()
    ob = bpy.data.objects.new(name, me); ob.location = loc; link(ob, coll)
    if mat: me.materials.append(mat)
    return ob

# ------------------------------------------------------------------ tubes, paths, beads (vessels, nerves)
def resample(pts, per=6):
    """Catmull-Rom smoothing through control points"""
    P = [Vector(p) for p in pts]
    if len(P) < 3: return P
    Q = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; out = []
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1], Q[i], Q[i + 1], Q[i + 2]
        for j in range(per):
            t = j / per; t2 = t * t; t3 = t2 * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-1]); return out
def _frames(pts):
    T = []
    for i in range(len(pts)):
        a = pts[max(i - 1, 0)]; b = pts[min(i + 1, len(pts) - 1)]; T.append((b - a).normalized())
    ref = Z if abs(T[0].z) < 0.9 else X
    N = (ref - T[0] * ref.dot(T[0])).normalized(); out = []
    for i, t in enumerate(T):
        if i > 0: N = (T[i - 1].rotation_difference(t) @ N).normalized()
        out.append((t, N, t.cross(N).normalized()))
    return out
def tube_verts(pts, radii, sides=14):
    V = []
    for p, (t, n, b), r in zip(pts, _frames(pts), radii):
        for k in range(sides):
            a = 2 * math.pi * k / sides; V.append(p + (n * math.cos(a) + b * math.sin(a)) * r)
    return V
def tube_obj(name, pts, radii, mat=None, sides=14, caps=True, coll=None, keys=None, loc=(0, 0, 0)):
    """smooth tube mesh along pts. keys={'ShapeKeyName': radii2} adds shape keys with the SAME topology"""
    pts = [Vector(p) for p in pts]
    if not hasattr(radii, "__len__"): radii = [radii] * len(pts)
    n = len(pts); F = []
    for i in range(n - 1):
        for k in range(sides):
            a = i * sides + k; b = i * sides + (k + 1) % sides; F.append((a, b, b + sides, a + sides))
    if caps: F.append(tuple(reversed(range(sides)))); F.append(tuple((n - 1) * sides + k for k in range(sides)))
    ob = mesh_obj(name, tube_verts(pts, radii, sides), F, loc, mat, coll)
    ob["wh3d_path"] = [c for p in pts for c in p]                      # 04 uses this to run beads / camera along it
    if keys:
        ob.shape_key_add(name="Basis")
        for kn, r2 in keys.items():
            sk = ob.shape_key_add(name=kn, from_mix=False)
            for i, v in enumerate(tube_verts(pts, r2, sides)): sk.data[i].co = v
    return ob
def path_from(ob): d = ob["wh3d_path"]; return Path([Vector(d[i:i + 3]) for i in range(0, len(d), 3)])
class Path:
    def __init__(self, pts):
        self.p = [Vector(x) for x in pts]; self.L = [0.0]
        for a, b in zip(self.p, self.p[1:]): self.L.append(self.L[-1] + (b - a).length)
        self.total = self.L[-1]
    def at(self, u):
        d = min(max(u, 0.0), 1.0) * self.total; i = max(1, min(len(self.L) - 1, bisect.bisect_left(self.L, d)))
        seg = self.L[i] - self.L[i - 1]; k = 0 if seg < 1e-9 else (d - self.L[i - 1]) / seg
        return self.p[i - 1].lerp(self.p[i], k), (self.p[i] - self.p[i - 1]).normalized()

def _hash01(seed):
    x = math.sin(seed * 127.1 + 311.7) * 43758.5453
    return x - math.floor(x)
def make_beads(prefix, n, radius, mat, coll=None):
    """ROUND4: many SMALL particles, not a pearl necklace. Each bead carries a fixed
    deterministic scatter (perpendicular offset in a disc, size factor, phase jitter)
    so the stream reads as a scattered cloud of molecules (medical-3D / EM reference),
    never big uniform white balls in single file."""
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=radius)
    me = bpy.data.meshes.new(prefix + "_mesh"); bm.to_mesh(me); bm.free(); me.shade_smooth(); me.materials.append(mat)
    out = []
    base = sum(ord(c) * (k + 3) for k, c in enumerate(prefix))
    for i in range(n):
        ob = bpy.data.objects.new(f"{prefix}_{i:02d}", me); link(ob, coll); ob.scale = (0, 0, 0)
        ang = 2 * math.pi * _hash01(base + i * 3 + 1)
        rad = 0.0095 * math.sqrt(_hash01(base + i * 3 + 2))     # disc radius, denser near centre
        ob["wh3d_scatter"] = [rad * math.cos(ang), rad * math.sin(ang),
                              0.60 + 0.75 * _hash01(base + i * 3 + 3),      # size factor 0.60-1.35
                              (_hash01(base + i * 7 + 5) - 0.5) * 0.8]      # phase jitter, in bead spacings
        out.append(ob)
    return out
def bead_pose(b, pos, tangent):
    """apply a bead's stored scatter around a path point; returns (world_offset_pos, size_factor)"""
    sc = list(b.get("wh3d_scatter", (0.0, 0.0, 1.0, 0.0)))
    t = tangent.normalized()
    ref = Z if abs(t.z) < 0.9 else X
    nrm = (ref - t * ref.dot(t)).normalized(); binm = t.cross(nrm).normalized()
    return pos + nrm * sc[0] + binm * sc[1], sc[2]
def animate_beads(beads, path, origin, f0, f1, speed, phase0=0.0, fade=0.06, stutter=None):
    """small glowing particles stream as a scattered cloud around the nerve path.
    speed(f) = path fractions per frame; stutter(f) -> 0..1 multiplier lets the signal hiccup (scrambled retina)."""
    n = len(beads)
    u = [phase0 + (i + list(b.get("wh3d_scatter", (0, 0, 1, 0)))[3]) / n for i, b in enumerate(beads)]
    with interp("CONSTANT"):
        for f in range(f0, f1 + 1):
            sp = speed(f) * (stutter(f) if stutter else 1.0)
            for i, b in enumerate(beads):
                u[i] = (u[i] + sp) % 1.0
                pos, tan = path.at(u[i]); pos, size = bead_pose(b, pos, tan)
                s = smooth(u[i] / fade) * smooth((1 - u[i]) / fade) * size
                b.location = Vector(origin) + pos; b.scale = (s, s, s)
                b.keyframe_insert("location", frame=f); b.keyframe_insert("scale", frame=f)

def key_value_node(nd, frame, value, socket=0):
    nd.outputs[socket].default_value = value; nd.outputs[socket].keyframe_insert("default_value", frame=frame)
def key_shape(ob, name, frame, value):
    sk = ob.data.shape_keys.key_blocks[name]; sk.value = value; sk.keyframe_insert("value", frame=frame)
def interp_table(tbl, f):
    """tbl = [(frame, value), ...] sorted; smooth interpolation between rows, clamped outside"""
    if f <= tbl[0][0]: return tbl[0][1]
    if f >= tbl[-1][0]: return tbl[-1][1]
    for (a, va), (b, vb) in zip(tbl, tbl[1:]):
        if a <= f <= b: return lerp(va, vb, smooth((f - a) / max(1e-6, b - a)))

# ------------------------------------------------------------------ cameras
def new_camera(name, lens=50.0, fstop=None, clip=(0.01, 400.0)):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.sensor_fit = "AUTO"; cd.clip_start, cd.clip_end = clip
    if fstop: cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
    ob = bpy.data.objects.new(name, cd); link(ob); return ob
def cam_key(cam, frame, loc, tgt, lens=None, roll=0.0, focus=None):
    """frame-height rule (portrait, sensor 36mm on the long side): visible height = 36 * distance / lens"""
    loc = Vector(loc); tgt = Vector(tgt)
    cam.location = loc
    q = (tgt - loc).to_track_quat("-Z", "Y")
    if roll: q = q @ Quaternion((0, 0, 1), math.radians(roll))
    cam.rotation_euler = q.to_euler("XYZ", cam.rotation_euler)
    cam.keyframe_insert("location", frame=frame); cam.keyframe_insert("rotation_euler", frame=frame)
    if lens is not None: cam.data.lens = lens; cam.data.keyframe_insert("lens", frame=frame)
    if cam.data.dof.use_dof:
        cam.data.dof.focus_distance = focus if focus else (tgt - loc).length
        cam.data.dof.keyframe_insert("focus_distance", frame=frame)
def clear_anim(ob):
    if ob.animation_data: ob.animation_data_clear()

# ------------------------------------------------------------------ rig helpers (MPFB2 default rig; from the pack's proven doc_pose.py)
CURLS = {"1": (8, 14, 10), "2": (18, 28, 18), "3": (22, 32, 20), "4": (26, 36, 22), "5": (30, 40, 24)}
ARM_KEY_BONES = [f"{b}.{s}" for b in ("shoulder01", "upperarm01", "upperarm02", "lowerarm01") for s in ("L", "R")]
def rot_world(arm, pb, axis, deg):
    update(); head = arm.matrix_world @ pb.head
    R = Matrix.Translation(head) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-head)
    pb.matrix = arm.matrix_world.inverted() @ R @ arm.matrix_world @ pb.matrix
def aim(arm, pb, d):
    update(); M = arm.matrix_world @ pb.matrix
    q = (M.to_3x3() @ Vector((0, 1, 0))).normalized().rotation_difference(d.normalized()); h = M.translation.copy()
    pb.matrix = arm.matrix_world.inverted() @ Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h) @ M
def relaxed_hands(arm, twist=35, curl=1.0, sides=("L", "R")):
    P = arm.pose.bones
    for side in sides:
        s = 1 if side == "L" else -1
        for f, angs in CURLS.items():
            for j, a in zip((1, 2, 3), angs):
                pb = P.get(f"finger{f}-{j}.{side}")
                if pb: pb.rotation_mode = "XYZ"; pb.rotation_euler = (math.radians(min(95, a * curl)), 0, 0)
        w = P.get(f"wrist.{side}")
        if w: w.rotation_mode = "XYZ"; w.rotation_euler = (math.radians(-8), 0, 0)
        la2 = P.get(f"lowerarm02.{side}")
        if la2: la2.rotation_mode = "XYZ"; la2.rotation_euler = (0, math.radians(s * twist), 0)
def arm_dirs(yaw_deg=0.0, swing=0.0, elbow=12.0, up_fwd=0.0, fore_fwd=0.0, side=1, out=0.16, fore_out=0.10):
    Rzm = Matrix.Rotation(math.radians(yaw_deg), 3, Z)
    up = Matrix.Rotation(math.radians(swing - up_fwd), 3, X) @ Vector((side * out, 0.0, -1.0))
    fa = Matrix.Rotation(math.radians(swing - up_fwd - elbow - fore_fwd), 3, X) @ Vector((side * fore_out, 0.0, -1.0))
    return Rzm @ up, Rzm @ fa
def pose_arms(arm, yaw_deg=0.0, swing_L=0.0, swing_R=0.0, elbow=12.0, up_fwd=0.0, fore_fwd=0.0, shoulder_drop=8.0, out=0.16, fore_out=0.10):
    P = arm.pose.bones
    for side, s, sw in (("L", 1, swing_L), ("R", -1, swing_R)):
        rot_world(arm, P["shoulder01." + side], Matrix.Rotation(math.radians(yaw_deg), 3, Z) @ Y, s * shoulder_drop)
        up, fa = arm_dirs(yaw_deg, sw, elbow, up_fwd, fore_fwd, s, out, fore_out)
        aim(arm, P["upperarm01." + side], up); aim(arm, P["upperarm02." + side], up); aim(arm, P["lowerarm01." + side], fa)
def _blend(a, b, k): return a.normalized().lerp(b.normalized(), k).normalized()
def reach_wrist(arm, side, target, pole_dir, k=1.0):
    """analytic 2-bone solve + 3 CCD passes: put the wrist (lowerarm02 tail) on a WORLD target. returns the residual error in m.
    MPFB arms are short (~0.50 m): callers must keep targets inside the reach (see check in 04)."""
    P = arm.pose.bones; Wm = arm.matrix_world; wp = lambda v: Wm @ v
    u1, u2, l1, l2 = (P[f"{b}.{side}"] for b in ("upperarm01", "upperarm02", "lowerarm01", "lowerarm02"))
    a = u1.length + u2.length; b = l1.length + l2.length
    S = wp(u1.head); u = target - S; d = min(u.length, a + b - 0.002); dn = u.normalized()
    x = (a * a - b * b + d * d) / (2 * d); h = math.sqrt(max(0.0, a * a - x * x))
    pole = pole_dir - dn * pole_dir.dot(dn); pole = pole.normalized(); E = S + dn * x + pole * h
    upd = _blend(wp(u1.tail) - wp(u1.head), E - S, k); aim(arm, u1, upd); aim(arm, u2, upd); update()
    aim(arm, l1, _blend(wp(l1.tail) - wp(l1.head), target - wp(l1.head), k))
    for _ in range(3):
        for bone, chain in ((u1, (u1, u2)), (l1, (l1,))):
            update(); o = wp(bone.head); wr = wp(l2.tail)
            q = Quaternion().slerp((wr - o).rotation_difference(target - o), k)
            for bb in chain:
                update(); M = Wm @ bb.matrix
                R = Matrix.Translation(o) @ q.to_matrix().to_4x4() @ Matrix.Translation(-o)
                bb.matrix = Wm.inverted() @ R @ M
                if bb is u1: update()
    update(); return (wp(l2.tail) - target).length
def key_bones(arm, names, frame):
    for n in names:
        pb = arm.pose.bones[n]
        pb.keyframe_insert("rotation_quaternion" if pb.rotation_mode == "QUATERNION" else "rotation_euler", frame=frame)
        pb.keyframe_insert("location", frame=frame)   # FIX (tungtung): posing writes pb.matrix (loc+rot); keying rotation alone lost the location part on save — the wrist solved to 0.0 mm in stage 04 but measured 36 mm off in the saved blend

# ------------------------------------------------------------------ face (ARKit units on the MPFB body shape keys)
def sym(**kw):
    out = {}
    for k, v in kw.items():
        if k.endswith("_"): out[k[:-1] + "Left"] = v; out[k[:-1] + "Right"] = v
        else: out[k] = v
    return out
EXPR = {
    "neutral":  sym(mouthSmile_=0.08),
    "annoyed":  sym(browDown_=0.45, eyeSquint_=0.35, mouthPress_=0.30, mouthFrown_=0.20, noseSneer_=0.15),
    "relief":   sym(mouthSmile_=0.35, browInnerUp=0.20, eyeBlink_=0.25, cheekSquint_=0.15),
    "itchy":    sym(browInnerUp=0.45, browDown_=0.30, eyeSquint_=0.50, mouthStretch_=0.25, mouthFrown_=0.30, noseSneer_=0.25),
    "frantic":  sym(browInnerUp=0.60, eyeWide_=0.35, jawOpen=0.22, mouthStretch_=0.40, mouthFrown_=0.35, browDown_=0.20),
    "exhausted":sym(browInnerUp=0.55, eyeBlink_=0.35, jawOpen=0.18, mouthFrown_=0.25, mouthPress_=0.15),
    "relieved": sym(mouthSmile_=0.45, browInnerUp=0.30, cheekSquint_=0.20, eyeBlink_=0.15),
}
FACE_UNITS = sorted({k for e in EXPR.values() for k in e} | {"eyeBlinkLeft", "eyeBlinkRight", "eyeLookUpLeft", "eyeLookUpRight",
                    "eyeLookInLeft", "eyeLookInRight", "eyeLookOutLeft", "eyeLookOutRight", "eyeLookDownLeft", "eyeLookDownRight",
                    "eyeWideLeft", "eyeWideRight", "browDownLeft", "browDownRight", "jawLeft", "jawRight", "mouthLeft", "mouthRight"})
BOOST = 1.5
def face_set(body, expr, extra=None, boost=BOOST):
    """set every !ex- shape key: expression recipe * boost, plus explicit overrides (extra, not boosted)"""
    want = EXPR[expr] if isinstance(expr, str) else expr
    for k in body.data.shape_keys.key_blocks:
        if not k.name.startswith("!ex-"): continue          # NEVER touch $md- body keys
        u = k.name[4:]; v = min(1.0, want.get(u, 0.0) * boost)
        if extra and u in extra: v = extra[u]
        k.value = v
def face_key(body, frame):
    for k in body.data.shape_keys.key_blocks:
        if k.name.startswith("!ex-"): k.keyframe_insert("value", frame=frame)

# ------------------------------------------------------------------ layout shared by sets + animation
SEAT_X = -0.25                 # where he sits on the sofa
SOFA_SEAT_Z = 0.45
SOFA_FRONT_Y = 2.40            # front edge of the seat cushion (sofa against the back wall, facing -Y toward camera)
def layout(m):
    """derive seat / stand / chair-grip positions from the measured character (measures.json written by 01_character)"""
    hip0 = Vector(m["hip0"]); ank = Vector(m["ankle"]); thigh, shin = m["thigh"], m["shin"]
    hip_seat = Vector((SEAT_X, SOFA_FRONT_Y + 0.22, max(SOFA_SEAT_Z + 0.11, ank.z + shin + 0.05)))
    feet_y = hip_seat.y - thigh * 0.97 - 0.03
    stand = Vector((SEAT_X, feet_y - ank.y, 0.0))                 # body origin when standing
    sh = Vector(m["shoulderL"]); shw = stand + sh + Vector((0, 0, -0.02))
    grip = Vector((shw.x + 0.13, shw.y - 0.10, shw.z - 0.40))     # top of the armchair back rail, inside the ~0.50 m reach
    wrist = grip + Vector((-0.02, 0.0, 0.045))                    # wrist just above the rail so the curled fingers land on the bar
    return dict(hip0=hip0, hip_seat=hip_seat, hip_stand=stand + hip0 + Vector((0, 0, -0.02)), feet_y=feet_y, stand=stand,
                ankle=ank, foot_x=abs(ank.x), shoulder_world=shw, grip=grip, wrist=wrist, thigh=thigh, shin=shin,
                arm_len=m["arm_a"] + m["arm_b"])
def load_measures():
    p = build_path("measures.json")
    if not os.path.exists(p): die("measures.json missing - run 01_character.py first")
    return json.load(open(p))
