# =====================================================================================
#  STAGE 00  -  paint the garment texture   ->  tex/tee_diffuse.png
#  Maroon tee with the brand (BRAND below) on the FRONT panel ONLY (house rule 5: a back print renders mirrored),
#  dark charcoal bottoms (the denim is recoloured; 01_character trims them to shorts).
#  BRAND comes from STEP 0 — the brand name the AI asked the user for first.
#  Set WH3D_BRAND to use your own brand; the default below is the EXAMPLE
#  video's brand only, never a default for a new video.
#
#  Run (either works):
#     blender -b --factory-startup --python 00_paint_tee.py
#     python3 00_paint_tee.py            (needs: pip install pillow numpy)
#  It works on MPFB's male_casualsuit06 texture; the UV coordinates below were taken from the
#  pack's own painted result (kid_tee: front panel top-left, back panel next to it, sleeve caps right).
# =====================================================================================
import os, sys, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

def need_pil():
    try:
        import PIL, numpy  # noqa
        return
    except ImportError:
        pass
    if C.HAVE_BPY:                                      # Blender's python: try to install pillow once
        import subprocess
        C.log("Pillow missing in Blender's Python - trying: pip install pillow")
        subprocess.run([sys.executable, "-m", "ensurepip"], check=False)
        r = subprocess.run([sys.executable, "-m", "pip", "install", "pillow"], check=False)
        try:
            import PIL  # noqa
            return
        except ImportError:
            pass
    C.die("Pillow/numpy are needed for painting. Run this file with a normal Python instead:  python3 00_paint_tee.py  "
          "(after: pip install pillow numpy). The output is just tex/tee_diffuse.png.")

def find_font():
    cands = [os.environ.get("WH3D_FONT", "")]
    for pat in ("/usr/share/fonts/**/DejaVuSans-Bold.ttf", "/usr/share/fonts/**/LiberationSans-Bold.ttf",
                "/usr/share/fonts/**/Arial*Bold*.ttf", "/usr/share/fonts/**/Roboto-Bold.ttf", "/usr/share/fonts/**/*Bold*.ttf",
                "/Library/Fonts/Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", "arialbd.ttf")):
        cands += glob.glob(pat, recursive=True)
    if C.HAVE_BPY:
        import bpy
        cands += glob.glob(os.path.join(bpy.utils.system_resource("DATAFILES"), "fonts", "*.ttf"))
    for c in cands:
        if c and os.path.isfile(c): return c
    return None

def main():
    need_pil()
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    import numpy as np
    SUIT = "male_casualsuit06"
    src = os.path.join(C.mpfb_data_dir(), "clothes", SUIT)
    diffuse, objf = os.path.join(src, SUIT + "_diffuse.png"), os.path.join(src, SUIT + ".obj")
    for p in (diffuse, objf):
        if not os.path.exists(p): C.die(f"missing MPFB asset file: {p}  (install the MPFB system assets pack)")
    img = Image.open(diffuse).convert("RGB"); W = img.size[0]
    if W != 2048: C.die(f"unexpected texture size {img.size}; this painter is calibrated for the 2048x2048 {SUIT} map")

    # UV island mask = exact cloth area of the map
    vt, faces = [], []
    for line in open(objf, encoding="utf8", errors="ignore"):
        if line.startswith("vt "):
            u, v = map(float, line.split()[1:3]); vt.append((u * W, (1 - v) * W))
        elif line.startswith("f "):
            faces.append([int(t.split("/")[1]) - 1 for t in line.split()[1:] if "/" in t and t.split("/")[1]])
    uv = Image.new("L", (W, W), 0); d = ImageDraw.Draw(uv)
    for f in faces:
        if len(f) >= 3: d.polygon([vt[i] for i in f], fill=255)
    uv = uv.filter(ImageFilter.MaxFilter(5))

    def patch(box, src_box):                       # cover a factory logo with clean fabric
        x0, y0, x1, y1 = box; w, h = x1 - x0, y1 - y0
        piece = img.crop(src_box).resize((w, h)); m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).rounded_rectangle([6, 6, w - 6, h - 6], 30, fill=255)
        img.paste(piece, (x0, y0), m.filter(ImageFilter.GaussianBlur(8)))
    patch((380, 250, 640, 330), (120, 520, 380, 600))        # small factory chest logo (front)
    patch((840, 220, 1580, 440), (900, 520, 1640, 740))      # big factory back logo

    def recolour(box, rgb, keep):
        x0, y0, x1, y1 = box; a = np.asarray(img).astype(np.float32) / 255.0; reg = a[y0:y1, x0:x1]
        lum = 0.299 * reg[..., 0] + 0.587 * reg[..., 1] + 0.114 * reg[..., 2]
        shade = lum / max(1e-4, np.percentile(lum, 70)); shade = 1 - keep + keep * np.clip(shade, 0, 1.3)
        new = np.clip(np.array(rgb, np.float32)[None, None, :] / 255.0 * shade[..., None], 0, 1)
        m = (np.asarray(uv.crop(box)) > 128)[..., None]
        reg[:] = np.where(m, new, reg); a[y0:y1, x0:x1] = reg
        return Image.fromarray((a * 255).astype(np.uint8))
    img = recolour((0, 0, 2048, 860), (112, 24, 38), 0.70)           # maroon tee panels + sleeve caps
    img = recolour((0, 860, 2048, 2048), (34, 36, 42), 0.35)         # dark charcoal bottoms (denim wash mostly removed)

    # ---- FRONT print only: BRAND, centred on the front chest panel (the panel with the scoop neck, left of the map)
    TEXT = os.environ.get("WH3D_BRAND", "Sakibulu")  # example brand only — set WH3D_BRAND to the brand from STEP 0
    CX, CY, TW = 372, 360, 470
    TEXT_FILL = 0.80   # ROUND3: was 0.97 -> last letter wrapped round the chest curve ("Sakibul"); raise if text looks small
    fp = find_font()
    def font(sz):
        if fp: return ImageFont.truetype(fp, sz)
        try: return ImageFont.load_default(size=sz)
        except TypeError: C.die("no TrueType font found and this Pillow cannot scale its default font. Set WH3D_FONT=/path/to/Bold.ttf")
    tmp = Image.new("RGBA", (TW, TW // 3), (0, 0, 0, 0)); dd = ImageDraw.Draw(tmp); sz = 12
    while dd.textlength(TEXT, font=font(sz + 4)) <= TW * TEXT_FILL: sz += 4
    f = font(sz); bb = dd.textbbox((0, 0), TEXT, font=f)
    dd.text(((TW - (bb[2] - bb[0])) / 2 - bb[0], (TW // 3 - (bb[3] - bb[1])) / 2 - bb[1]), TEXT, font=f, fill=(250, 244, 232, 255))
    img.paste(tmp, (CX - TW // 2, CY - TW // 6), tmp)

    # ---- sanity: NOTHING printed on the back panel (x 880..1480, y 100..800) - cream ink pixels must be absent there
    a = np.asarray(img.crop((880, 100, 1480, 800))).astype(int)
    ink = ((a[..., 0] > 225) & (a[..., 1] > 215) & (a[..., 2] > 200)).sum()
    if ink > 40: C.die(f"{ink} light pixels found on the back panel - a back print would render mirrored. Check the UV boxes in this script.")
    os.makedirs(C.TEX_DIR, exist_ok=True)
    out = os.path.join(C.TEX_DIR, "tee_diffuse.png"); img.save(out)
    img.resize((1024, 1024)).save(os.path.join(C.TEX_DIR, "tee_preview.jpg"), quality=88)
    C.log("saved", out, "(+ tee_preview.jpg - LOOK at it: print must sit on the FRONT panel only)")

if __name__ == "__main__":
    C.stage("00 paint tee texture", main)
