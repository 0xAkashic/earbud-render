# Sakibulu Earbud - gate stills. Every object hand-built detailed mesh (lofts/lathes/tubes,
# layered battery, ossicles, cochlea, grille holes, contacts, bin ribs...), no plain boxes.
# Reuses itch character+room (02_set.blend) + common.py helpers. Blender 5.2.5, Cycles.
import os, sys, math, random, json
HERE = os.path.dirname(os.path.abspath(__file__))
ITCH = os.path.join(HERE, "..", "..", "itch", "package")
sys.path.insert(0, ITCH)
import common as C
import bpy, bmesh
from mathutils import Vector, Matrix, Quaternion

R = random.Random(11)
TAU = 2 * math.pi
X, Y, Z = C.X, C.Y, C.Z
GATE = os.path.join(HERE, "gate_stills"); os.makedirs(GATE, exist_ok=True)
TEST = os.environ.get("EB_TEST")          # comma shot numbers, low res/samples
ONLY = [int(s) for s in TEST.split(",")] if TEST else ([int(s) for s in os.environ["EB_SHOTS"].split(",")] if os.environ.get("EB_SHOTS") else None)

# ---------------------------------------------------------------- materials
def mat(name, base, rough=0.45, **kw):
    m = bpy.data.materials.get(name)
    if m: return m
    return C.new_mat(name, base=base, rough=rough, **kw)
M = {}
def mats():
    M['shell']  = mat('EB_ShellWhite', (0.80,0.82,0.86), 0.34, coat=0.5, coat_rough=0.3)
    M['shell2'] = mat('EB_ShellInner', (0.75,0.78,0.82), 0.4)
    M['silicone']=mat('EB_Silicone', (0.85,0.87,0.90), 0.65, sss=0.3)
    M['dark']   = mat('EB_Dark', (0.05,0.05,0.06), 0.6)
    M['gold']   = mat('EB_Gold', (0.85,0.62,0.18), 0.25, metal=1.0)
    M['copper'] = mat('EB_Copper', (0.72,0.35,0.16), 0.3, metal=1.0)
    M['steel']  = mat('EB_Steel', (0.68,0.70,0.74), 0.32, metal=0.85)
    M['band']   = mat('EB_Band', (0.04,0.20,0.28), 0.4, coat=0.4)
    M['alu']    = mat('EB_Alu', (0.45,0.47,0.50), 0.35, metal=1.0)
    M['pcb']    = mat('EB_PCB', (0.02,0.32,0.14), 0.45)
    M['chip']   = mat('EB_Chip', (0.08,0.08,0.10), 0.35)
    M['sep']    = mat('EB_Separator', (0.92,0.88,0.78), 0.8)
    M['anode']  = mat('EB_Anode', (0.16,0.15,0.15), 0.55)
    M['cathode']= mat('EB_Cathode', (0.35,0.30,0.42), 0.5)
    M['skin']   = mat('EB_SkinIn', (0.36,0.13,0.09), 0.38, coat=0.45, sss=0.5, sss_rad=(0.6,0.25,0.15))
    M['skin2']  = mat('EB_SkinDeep', (0.26,0.085,0.065), 0.42, coat=0.4, sss=0.5)
    M['wax']    = mat('EB_Wax', (0.55,0.36,0.10), 0.35, coat=0.5)
    M['drum']   = mat('EB_Eardrum', (0.85,0.62,0.52), 0.35, coat=0.5, sss=0.45, alpha=0.96)
    M['bone']   = mat('EB_Bone', (0.88,0.80,0.68), 0.42, sss=0.25)
    M['cochlea']= mat('EB_Cochlea', (0.72,0.45,0.38), 0.38, coat=0.45, sss=0.4)
    M['nerve']  = mat('EB_Nerve', (0.95,0.78,0.35), 0.4, sss=0.3)
    M['hot']    = mat('EB_HotGlow', (0.08,0.02,0.0), 0.5, emit=(1.0,0.32,0.03), emit_str=2.6)
    M['hot2']   = mat('EB_HotCore', (0.08,0.02,0.0), 0.5, emit=(1.0,0.55,0.08), emit_str=4.5)
    M['flame']  = mat('EB_Flame', (0.05,0.01,0.0), 0.6, emit=(1.0,0.26,0.01), emit_str=2.4, alpha=1.0)
    M['flameY'] = mat('EB_FlameY', (0.05,0.02,0.0), 0.6, emit=(1.0,0.52,0.05), emit_str=2.8, alpha=1.0)
    M['smoke']  = mat('EB_Smoke', (0.32,0.32,0.34), 0.95, alpha=0.45)
    M['spark']  = mat('EB_Spark', (1.0,0.8,0.3), 0.5, emit=(1.0,0.75,0.2), emit_str=6.0)
    M['bin']    = mat('EB_Bin', (0.16,0.42,0.48), 0.4, coat=0.3)
    M['binIn']  = mat('EB_BinIn', (0.10,0.26,0.30), 0.6)
    M['led']    = mat('EB_LED', (0.1,0.5,0.2), 0.4, emit=(0.2,1.0,0.4), emit_str=2.0)
    for k in ('flame','flameY','smoke','drum'):
        try: M[k].surface_render_method = 'DITHERED'
        except Exception: pass

# ---------------------------------------------------------------- realism upgrade
# Akash: 'সমস্ত কিছু আসল কর যেন Zack D Films-এর মতো আউটপুট পাই' — procedural shader
# detail only (no downloads / AI images): pore & weave bump, vein tissue, brushed
# metal, printed label band, wet coat + SSS, gradient world, rim light, contact AO.
def _bsdf(m):
    return next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'), None)
def _node(m, kind, x=0, y=0, **props):
    n=m.node_tree.nodes.new(kind); n.location=(x,y)
    for k,v in props.items():
        try: setattr(n,k,v)
        except Exception: pass
    return n
def _link(m,a,ao,b,bi): m.node_tree.links.new(a.outputs[ao], b.inputs[bi])
def _mix_base(m,b,src_socket,fac,blend='MULTIPLY'):
    mix=_node(m,'ShaderNodeMix',-260,300); mix.data_type='RGBA'; mix.blend_type=blend
    inp=b.inputs['Base Color']
    if inp.links: m.node_tree.links.new(inp.links[0].from_socket, mix.inputs[6])
    else: mix.inputs[6].default_value=inp.default_value[:]
    m.node_tree.links.new(src_socket, mix.inputs[7])
    mix.inputs[0].default_value=fac
    m.node_tree.links.new(mix.outputs[2], inp)
def _bump_chain(m,b,height_socket,strength,distance=0.02):
    bump=_node(m,'ShaderNodeBump',-260,-80); bump.inputs['Strength'].default_value=strength
    bump.inputs['Distance'].default_value=distance
    m.node_tree.links.new(height_socket, bump.inputs['Height'])
    inp=b.inputs['Normal']
    if inp.links: m.node_tree.links.new(inp.links[0].from_socket, bump.inputs['Normal'])
    m.node_tree.links.new(bump.outputs['Normal'], inp)
def _rough_var(m,b,fac_socket,lo,hi):
    inp=b.inputs['Roughness']
    if inp.links: return
    mr=_node(m,'ShaderNodeMapRange',-260,60)
    mr.inputs['From Min'].default_value=0.0; mr.inputs['From Max'].default_value=1.0
    mr.inputs['To Min'].default_value=lo; mr.inputs['To Max'].default_value=hi
    m.node_tree.links.new(fac_socket, mr.inputs['Value'])
    m.node_tree.links.new(mr.outputs['Result'], inp)
def detail(m, scale=6.0, bump=0.25, dist=0.015, rough=None, color_var=0.18,
           tex='noise', coord='Generated', stretch=(1,1,1), detail_lvl=6.0, w=0.0):
    """Procedural micro-detail: colour variation + bump + roughness variation."""
    if m is None: return
    b=_bsdf(m)
    if b is None: return
    tc=_node(m,'ShaderNodeTexCoord',-900,0)
    mp=_node(m,'ShaderNodeMapping',-760,0)
    mp.inputs['Scale'].default_value=(scale*stretch[0],scale*stretch[1],scale*stretch[2])
    _link(m,tc,coord,mp,'Vector')
    if tex=='voronoi':
        tx=_node(m,'ShaderNodeTexVoronoi',-580,0); tx.feature='F1'
        try: tx.inputs['Scale'].default_value=1.0
        except Exception: pass
        fac_out='Distance'; col_out='Color'
    elif tex=='checker':
        tx=_node(m,'ShaderNodeTexChecker',-580,0); fac_out='Factor'; col_out='Color'
    elif tex=='wave':
        tx=_node(m,'ShaderNodeTexWave',-580,0); tx.wave_type='BANDS'; tx.bands_direction='Z'
        tx.inputs['Distortion'].default_value=6.0; tx.inputs['Detail'].default_value=4.0
        fac_out='Factor'; col_out='Color'
    else:
        tx=_node(m,'ShaderNodeTexNoise',-580,0)
        tx.inputs['Detail'].default_value=detail_lvl; tx.inputs['Roughness'].default_value=0.72
        if w and 'W' in tx.inputs: tx.inputs['W'].default_value=w
        fac_out='Factor'; col_out='Color'
    _link(m,mp,'Vector',tx,'Vector')
    if color_var:
        ramp=_node(m,'ShaderNodeValToRGB',-400,300)
        lo=1.0-color_var; hi=1.0+color_var*0.55
        ramp.color_ramp.elements[0].color=(lo,lo,lo,1); ramp.color_ramp.elements[1].color=(hi,hi,hi,1)
        _link(m,tx,fac_out,ramp,'Factor')
        _mix_base(m,b,ramp.outputs['Color'],1.0)
    if bump: _bump_chain(m,b,tx.outputs[fac_out],bump,dist)
    if rough: _rough_var(m,b,tx.outputs[fac_out],rough[0],rough[1])
def veins(m, scale=5.0, strength=0.55, dark=(0.30,0.05,0.05)):
    """Voronoi distance-to-edge -> dark red vein network multiplied into base."""
    b=_bsdf(m)
    if b is None: return
    tc=_node(m,'ShaderNodeTexCoord',-900,-420)
    mp=_node(m,'ShaderNodeMapping',-760,-420); mp.inputs['Scale'].default_value=(scale,scale,scale)
    _link(m,tc,'Generated',mp,'Vector')
    vo=_node(m,'ShaderNodeTexVoronoi',-580,-420); vo.feature='DISTANCE_TO_EDGE'
    _link(m,mp,'Vector',vo,'Vector')
    ramp=_node(m,'ShaderNodeValToRGB',-400,-420)
    ramp.color_ramp.elements[0].position=0.0; ramp.color_ramp.elements[0].color=(*dark,1)
    ramp.color_ramp.elements[1].position=0.16; ramp.color_ramp.elements[1].color=(1,1,1,1)
    _link(m,vo,'Distance',ramp,'Factor')
    _mix_base(m,b,ramp.outputs['Color'],strength)
    _bump_chain(m,b,vo.outputs['Distance'],0.18,0.01)
def set_bsdf(m, **kw):
    b=_bsdf(m)
    if b: C.setp(b, **kw)
    return b

def realism_upgrade():
    # ---- earbud: glossy clearcoat shell, matte translucent silicone
    set_bsdf(M['shell'], rough=0.16, coat=1.0, coat_rough=0.10, spec=0.65)
    detail(M['shell'], scale=90, bump=0.05, dist=0.002, rough=(0.10,0.22), color_var=0.03)
    set_bsdf(M['shell2'], rough=0.30, coat=0.6, coat_rough=0.25)
    detail(M['shell2'], scale=70, bump=0.06, dist=0.002, color_var=0.04)
    set_bsdf(M['silicone'], rough=0.48, sss=0.55, sss_rad=(0.7,0.75,0.8), coat=0.25, coat_rough=0.4)
    detail(M['silicone'], scale=60, bump=0.08, dist=0.003, rough=(0.38,0.58), color_var=0.05)
    set_bsdf(M['dark'], rough=0.42, coat=0.4, coat_rough=0.3)
    detail(M['pcb'], scale=26, bump=0.15, dist=0.004, color_var=0.25, tex='voronoi')
    detail(M['chip'], scale=40, bump=0.05, dist=0.002, rough=(0.25,0.45), color_var=0.06)
    # ---- battery: brushed steel, printed label band (stripes/bars, no readable text)
    set_bsdf(M['steel'], rough=0.30, metal=1.0)
    detail(M['steel'], scale=14, bump=0.10, dist=0.004, rough=(0.18,0.42), color_var=0.10, stretch=(6,6,0.35))
    set_bsdf(M['alu'], rough=0.34, metal=1.0)
    detail(M['alu'], scale=12, bump=0.08, dist=0.004, rough=(0.22,0.46), color_var=0.10, stretch=(5,5,0.4))
    set_bsdf(M['copper'], rough=0.28, metal=1.0)
    detail(M['copper'], scale=10, bump=0.08, dist=0.004, rough=(0.16,0.40), color_var=0.16)
    set_bsdf(M['gold'], rough=0.22, metal=1.0)
    detail(M['gold'], scale=20, bump=0.04, dist=0.002, rough=(0.14,0.32), color_var=0.06)
    band=M['band']; set_bsdf(band, rough=0.34, coat=0.7, coat_rough=0.22)
    bb=_bsdf(band)
    tc=_node(band,'ShaderNodeTexCoord',-900,520); mp=_node(band,'ShaderNodeMapping',-760,520)
    mp.inputs['Scale'].default_value=(1,1,1.2)
    _link(band,tc,'Generated',mp,'Vector')
    wv=_node(band,'ShaderNodeTexWave',-580,520); wv.wave_type='BANDS'; wv.bands_direction='Z'
    wv.wave_profile='SIN'; wv.inputs['Scale'].default_value=0.8; _link(band,mp,'Vector',wv,'Vector')
    ramp=_node(band,'ShaderNodeValToRGB',-400,520)
    ramp.color_ramp.elements[0].position=0.30; ramp.color_ramp.elements[0].color=(0.02,0.30,0.42,1)
    ramp.color_ramp.elements[1].position=0.72; ramp.color_ramp.elements[1].color=(0.65,0.85,0.90,1)
    _link(band,wv,'Factor',ramp,'Factor'); _mix_base(band,bb,ramp.outputs['Color'],0.75,blend='MIX')
    detail(band, scale=46, bump=0.05, dist=0.002, rough=(0.24,0.44), color_var=0.08, tex='checker')
    detail(M['sep'], scale=30, bump=0.20, dist=0.006, color_var=0.14)
    detail(M['anode'], scale=24, bump=0.22, dist=0.006, rough=(0.42,0.66), color_var=0.22)
    detail(M['cathode'], scale=24, bump=0.22, dist=0.006, rough=(0.38,0.62), color_var=0.22)
    # ---- ear tissue: wet glossy, SSS, veins, folds
    for k,sc,bp in (('skin',5.0,0.42),('skin2',4.0,0.48)):
        set_bsdf(M[k], rough=0.26, coat=0.85, coat_rough=0.18, sss=0.65, sss_rad=(0.75,0.28,0.16), spec=0.6)
        detail(M[k], scale=sc, bump=bp, dist=0.035, rough=(0.16,0.36), color_var=0.30, w=3.1)
        detail(M[k], scale=sc*7, bump=0.22, dist=0.010, color_var=0.14, w=7.7)
        veins(M[k], scale=4.2, strength=0.5)
    set_bsdf(M['wax'], rough=0.20, coat=0.9, coat_rough=0.15, sss=0.6, sss_rad=(0.8,0.5,0.15))
    detail(M['wax'], scale=9, bump=0.35, dist=0.02, rough=(0.12,0.32), color_var=0.35)
    set_bsdf(M['drum'], rough=0.24, coat=0.8, coat_rough=0.2, sss=0.7, sss_rad=(0.85,0.45,0.3), alpha=0.94)
    detail(M['drum'], scale=8, bump=0.20, dist=0.012, color_var=0.18)
    veins(M['drum'], scale=7.0, strength=0.35, dark=(0.55,0.18,0.14))
    set_bsdf(M['bone'], rough=0.36, sss=0.35, sss_rad=(0.7,0.55,0.4), coat=0.35, coat_rough=0.3)
    detail(M['bone'], scale=11, bump=0.28, dist=0.014, rough=(0.26,0.50), color_var=0.20)
    set_bsdf(M['cochlea'], rough=0.22, coat=0.9, coat_rough=0.16, sss=0.55, sss_rad=(0.8,0.4,0.28))
    detail(M['cochlea'], scale=7, bump=0.30, dist=0.02, rough=(0.14,0.32), color_var=0.26)
    veins(M['cochlea'], scale=5.5, strength=0.4)
    set_bsdf(M['nerve'], rough=0.32, coat=0.6, coat_rough=0.25, sss=0.45)
    detail(M['nerve'], scale=16, bump=0.25, dist=0.008, color_var=0.18, stretch=(1,1,0.25))
    # ---- flames: white-yellow base -> orange -> deep red tip, emissive gradient
    for k,hot_col in (('flame',(1.0,0.55,0.10)),('flameY',(1.0,0.78,0.25))):
        m=M[k]; b=_bsdf(m)
        tc=_node(m,'ShaderNodeTexCoord',-900,300)
        sep=_node(m,'ShaderNodeSeparateXYZ',-740,300); _link(m,tc,'Generated',sep,'Vector')
        ramp=_node(m,'ShaderNodeValToRGB',-560,300)
        ramp.color_ramp.elements[0].position=0.0; ramp.color_ramp.elements[0].color=(1.0,0.80,0.38,1)
        ramp.color_ramp.elements[1].position=1.0; ramp.color_ramp.elements[1].color=(0.72,0.10,0.01,1)
        mid=ramp.color_ramp.elements.new(0.25); mid.color=(*hot_col,1)
        _link(m,sep,'Z',ramp,'Factor')
        for inp_name in ('Emission Color','Emission'):
            if inp_name in b.inputs:
                m.node_tree.links.new(ramp.outputs['Color'], b.inputs[inp_name]); break
        C.setp(b, emit_str=2.3, base=(0.25,0.04,0.0))
        detail(m, scale=5, bump=0.3, dist=0.03, color_var=0.0)
    set_bsdf(M['spark'], emit_str=9.0)
    set_bsdf(M['hot'], emit_str=3.4); set_bsdf(M['hot2'], emit_str=6.0)
    # smoke: noise-broken alpha
    sm=M['smoke']; sb=_bsdf(sm)
    tc=_node(sm,'ShaderNodeTexCoord',-900,0); mp=_node(sm,'ShaderNodeMapping',-760,0)
    mp.inputs['Scale'].default_value=(3.5,3.5,3.5); _link(sm,tc,'Generated',mp,'Vector')
    nz=_node(sm,'ShaderNodeTexNoise',-580,0); nz.inputs['Detail'].default_value=7.0
    _link(sm,mp,'Vector',nz,'Vector')
    mr=_node(sm,'ShaderNodeMapRange',-400,0)
    mr.inputs['To Min'].default_value=0.10; mr.inputs['To Max'].default_value=0.62
    _link(sm,nz,'Factor',mr,'Value'); sm.node_tree.links.new(mr.outputs['Result'], sb.inputs['Alpha'])
    detail(sm, scale=4, bump=0.4, dist=0.05, color_var=0.3)
    # ---- bin plastic + backdrops
    set_bsdf(M['bin'], rough=0.34, coat=0.6, coat_rough=0.28)
    detail(M['bin'], scale=34, bump=0.10, dist=0.005, rough=(0.24,0.46), color_var=0.10)
    detail(M['binIn'], scale=30, bump=0.12, dist=0.005, color_var=0.12)
    for nm in ('EB_Backdrop','EB_Backdrop2'):
        m=bpy.data.materials.get(nm)
        if m: detail(m, scale=2.2, bump=0.15, dist=0.05, color_var=0.34, w=1.3)
    # ---- man: skin pores/SSS (MPFB group inputs), tee weave+sheen, hair strands
    body_mat=bpy.data.materials.get('Human.body')
    if body_mat:
        for n in body_mat.node_tree.nodes:
            if n.type=='GROUP':
                vals={'Roughness':0.42,'Clearcoat':0.35,'Clearcoat Roughness':0.35,
                      'Pore scale':1.35,'Pore detail':1.3,'Pore strength':1.5,
                      'SSS strength':0.85,'SSS radius scale':1.25,
                      'SSS radius R':0.85,'SSS radius G':0.38,'SSS radius B':0.22,
                      'Brightness':0.87,'Contrast':1.04}
                for k,v in vals.items():
                    if k in n.inputs:
                        try: n.inputs[k].default_value=v
                        except Exception: pass
    tee=bpy.data.materials.get('Human.male_casualsuit06')
    if tee:
        set_bsdf(tee, rough=0.82, sheen=0.55, sheen_rough=0.55)
        detail(tee, scale=260, bump=0.30, dist=0.0016, rough=(0.70,0.92), color_var=0.07, tex='checker', coord='UV')
        detail(tee, scale=14, bump=0.16, dist=0.006, color_var=0.10, coord='UV', w=5.2)
    hair=bpy.data.materials.get('Human.short02')
    if hair:
        hb=set_bsdf(hair, rough=0.68, sheen=0.15, sheen_rough=0.5, coat=0.0)
        if hb and 'Anisotropic' in hb.inputs: hb.inputs['Anisotropic'].default_value=0.65
        detail(hair, scale=170, bump=0.55, dist=0.0022, rough=(0.40,0.66), color_var=0.12, coord='UV', stretch=(0.14,1,1))
        detail(hair, scale=22, bump=0.25, dist=0.006, color_var=0.10, coord='UV', w=9.1)
        _mix_base(hair,hb,_node(hair,'ShaderNodeRGB',-400,-300).outputs['Color'],1.0)
        for n in hair.node_tree.nodes:
            if n.type=='RGB': n.outputs['Color'].default_value=(0.42,0.40,0.40,1)
    for nm in ('Human.eyebrow001','Human.eyelashes01'):
        m=bpy.data.materials.get(nm)
        if m: set_bsdf(m, rough=0.5, sheen=0.5, sheen_rough=0.45)
    eyes=bpy.data.materials.get('Human.high-poly')
    if eyes:
        set_bsdf(eyes, rough=0.08, coat=1.0, coat_rough=0.05, spec=0.7)
    teeth=bpy.data.materials.get('Human.teeth_base')
    if teeth: set_bsdf(teeth, rough=0.22, coat=0.7, coat_rough=0.15, sss=0.3)
    # ---- room: sofa weave, wall plaster, floor/table wood grain, rug, curtain
    sofa=bpy.data.materials.get('Sofa')
    if sofa:
        set_bsdf(sofa, rough=0.94, sheen=0.65, sheen_rough=0.6)
        detail(sofa, scale=90, bump=0.38, dist=0.004, color_var=0.10, tex='checker', coord='Object')
        detail(sofa, scale=7, bump=0.22, dist=0.02, color_var=0.14, coord='Object', w=2.2)
    wall=bpy.data.materials.get('Wall')
    if wall:
        set_bsdf(wall, rough=0.92)
        detail(wall, scale=26, bump=0.20, dist=0.006, rough=(0.82,0.97), color_var=0.07, coord='Object')
        detail(wall, scale=2.4, bump=0.12, dist=0.03, color_var=0.09, coord='Object', w=4.4)
    for nm,sc in (('Floor',2.6),('Wood',3.4),('WoodDark',3.4)):
        m=bpy.data.materials.get(nm)
        if m:
            set_bsdf(m, rough=0.36, coat=0.45, coat_rough=0.24)
            detail(m, scale=sc, bump=0.30, dist=0.010, rough=(0.22,0.50), color_var=0.30, tex='wave', coord='Object')
            detail(m, scale=38, bump=0.12, dist=0.003, color_var=0.10, coord='Object', w=6.6)
    for nm in ('Rug','RugBorder','Curtain','Throw','Pillow1','Pillow2','Chair','ChairCushion'):
        m=bpy.data.materials.get(nm)
        if m:
            set_bsdf(m, sheen=0.55, sheen_rough=0.6)
            detail(m, scale=110, bump=0.34, dist=0.003, color_var=0.10, tex='checker', coord='Object')
    for nm in ('Ceramic','Plastic','Metal','WhitePaint','Paint','Pot','Book1','Book2','Leaf'):
        m=bpy.data.materials.get(nm)
        if m:
            detail(m, scale=44, bump=0.08, dist=0.003, rough=(0.24,0.52), color_var=0.08, coord='Object')
    print("REALISM UPGRADE APPLIED", flush=True)

def gradient_world(strength=0.42):
    """HDRI-like procedural gradient world: warm horizon, cool top, dark floor bounce."""
    sc=bpy.context.scene
    w=sc.world or bpy.data.worlds.new("World"); sc.world=w
    try: w.use_nodes=True
    except Exception: pass
    nt=w.node_tree; nt.nodes.clear()
    out=nt.nodes.new('ShaderNodeOutputWorld'); out.location=(320,0)
    bg=nt.nodes.new('ShaderNodeBackground'); bg.location=(120,0)
    bg.inputs['Strength'].default_value=strength
    tc=nt.nodes.new('ShaderNodeTexCoord'); tc.location=(-640,0)
    sep=nt.nodes.new('ShaderNodeSeparateXYZ'); sep.location=(-480,0)
    ramp=nt.nodes.new('ShaderNodeValToRGB'); ramp.location=(-300,0)
    ramp.color_ramp.elements[0].position=0.0; ramp.color_ramp.elements[0].color=(0.10,0.08,0.07,1)
    ramp.color_ramp.elements[1].position=1.0; ramp.color_ramp.elements[1].color=(0.42,0.52,0.68,1)
    mid=ramp.color_ramp.elements.new(0.48); mid.color=(0.98,0.78,0.55,1)
    mid2=ramp.color_ramp.elements.new(0.66); mid2.color=(0.72,0.72,0.74,1)
    mr=nt.nodes.new('ShaderNodeMapRange'); mr.location=(-300,-220)
    mr.inputs['From Min'].default_value=-1.0; mr.inputs['From Max'].default_value=1.0
    nt.links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    nt.links.new(sep.outputs['Z'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], ramp.inputs['Factor'])
    nt.links.new(ramp.outputs['Color'], bg.inputs['Color'])
    nt.links.new(bg.outputs['Background'], out.inputs['Surface'])
    print("GRADIENT WORLD", strength, flush=True)

# ---------------------------------------------------------------- color fix
# Akash: 'Color ta realistic na, tmi color ta thik koro tahole hbe'.
# Root causes: Khronos PBR Neutral + huge stacked lights (Window 360 + Ceiling 80
# + Front 45 + WarmKey 86...) washed everything pale; hair multiplied by 0.42 grey;
# shell/skin albedos near-white in linear; clearcoat blowout. Fix = AgX + balanced
# warm key / neutral fill, realistic albedos (linear), saturation where needed.
COLOR_VARIANT = os.environ.get("EB_COLOR", "A").upper()
COLOR = {
 # variant: view, look, exposure, light_scale(ext), skin_bright, sat(room/tee)
 "A": dict(view="Filmic", look="Medium High Contrast", exposure=-0.12, ext=0.44,
           skin_b=0.44, sat=1.22, world=0.18),
 "B": dict(view="AgX", look="AgX - Punchy", exposure=-0.42, ext=0.38,
           skin_b=0.66, sat=1.30, world=0.14),
 "C": dict(view="Filmic", look="Medium High Contrast", exposure=-0.18, ext=0.46,
           skin_b=0.74, sat=1.22, world=0.18),
}[COLOR_VARIANT if COLOR_VARIANT in ("A","B","C") else "A"]

def _hsv_boost(m, sat=1.2, val=1.0):
    """Insert Hue/Saturation/Value in front of Base Color (keeps print whites ~white)."""
    b=_bsdf(m)
    if b is None: return
    hsv=_node(m,'ShaderNodeHueSaturation',-120,300)
    hsv.inputs['Saturation'].default_value=sat; hsv.inputs['Value'].default_value=val
    inp=b.inputs['Base Color']
    if inp.links: m.node_tree.links.new(inp.links[0].from_socket, hsv.inputs['Color'])
    else: hsv.inputs['Color'].default_value=inp.default_value[:]
    m.node_tree.links.new(hsv.outputs['Color'], inp)

def _set_base(m, rgb):
    """Set albedo under existing detail multiplies: detail() multiplies base by ~0.7-1.16
    grey ramps, so writing the Principled default only works when unlinked; when linked
    the mix chain starts from this default, so it still takes effect."""
    b=_bsdf(m)
    if b: b.inputs['Base Color'].default_value=(*rgb,1.0)

def color_fix():
    sc=bpy.context.scene
    try: sc.view_settings.view_transform=COLOR['view']
    except Exception as e: print("COLOR view fail",e,flush=True)
    try: sc.view_settings.look=COLOR['look']
    except Exception as e: print("COLOR look fail",e,flush=True)
    sc.view_settings.exposure=COLOR['exposure']; sc.view_settings.gamma=1.0
    # ---- man skin: warm brown South-Asian tone, less coat/SSS blowout
    body_mat=bpy.data.materials.get('Human.body')
    if body_mat:
        for n in body_mat.node_tree.nodes:
            if n.type=='GROUP':
                vals={'Brightness':COLOR['skin_b'],'Contrast':1.10,'Roughness':0.52,
                      'Clearcoat':0.12,'Clearcoat Roughness':0.45,
                      'SSS strength':0.50,'SSS radius scale':0.9,
                      'SSS radius R':0.70,'SSS radius G':0.30,'SSS radius B':0.16,
                      'colorMixInStrength':0.45}
                for k,v in vals.items():
                    if k in n.inputs: n.inputs[k].default_value=v
                if 'colorMixIn' in n.inputs:
                    n.inputs['colorMixIn'].default_value=(0.35,0.16,0.09,1.0)
    if body_mat: _hsv_boost(body_mat, sat=1.38, val=0.92)
    # ---- hair near-black warm (was 0.42 grey multiply = grey cap)
    hair=bpy.data.materials.get('Human.short02')
    if hair:
        set_bsdf(hair, rough=0.38, sheen=0.0, spec=0.25)
        for n in hair.node_tree.nodes:
            if n.type=='RGB': n.outputs['Color'].default_value=(0.008,0.006,0.005,1)
    for nm in ('Human.eyebrow001','Human.eyelashes01'):
        m=bpy.data.materials.get(nm)
        if m: _hsv_boost(m, sat=1.0, val=0.35)
    # ---- tee deep maroon: saturate + deepen (print stays light)
    tee=bpy.data.materials.get('Human.male_casualsuit06')
    if tee: _hsv_boost(tee, sat=1.45, val=0.78)
    # ---- earbud shell: real white plastic albedo, less coat
    _set_base(M['shell'], (0.72,0.74,0.78)); set_bsdf(M['shell'], rough=0.30, coat=0.45, coat_rough=0.28, spec=0.5)
    _set_base(M['shell2'], (0.62,0.65,0.69)); set_bsdf(M['shell2'], rough=0.42, coat=0.3)
    _set_base(M['silicone'], (0.72,0.74,0.78)); set_bsdf(M['silicone'], rough=0.58, sss=0.35, coat=0.1)
    # ---- tissue wet pink-red (not salmon, not brown)
    _set_base(M['skin'], (0.40,0.105,0.075)); set_bsdf(M['skin'], rough=0.34, coat=0.5, coat_rough=0.3, sss=0.45, sss_rad=(0.65,0.24,0.14))
    _set_base(M['skin2'], (0.28,0.065,0.05)); set_bsdf(M['skin2'], rough=0.38, coat=0.45, coat_rough=0.32, sss=0.45)
    _set_base(M['drum'], (0.62,0.34,0.26)); set_bsdf(M['drum'], rough=0.32, coat=0.5, sss=0.5)
    _set_base(M['cochlea'], (0.48,0.22,0.17)); set_bsdf(M['cochlea'], rough=0.30, coat=0.55, sss=0.4)
    _set_base(M['bone'], (0.72,0.62,0.48)); set_bsdf(M['bone'], rough=0.44, coat=0.2, sss=0.25)
    _set_base(M['wax'], (0.48,0.27,0.06)); set_bsdf(M['wax'], rough=0.28, coat=0.6, sss=0.45)
    vein=bpy.data.materials.get('EB_Vein')
    if vein: _set_base(vein,(0.20,0.015,0.02))
    # ---- flames saturated orange-yellow, stronger emission
    for k in ('flame','flameY'):
        set_bsdf(M[k], emit_str=1.55)
        for n in M[k].node_tree.nodes:
            if n.type=='VALTORGB':
                n.color_ramp.elements[0].color=(1.0,0.38,0.01,1)
                for _e in n.color_ramp.elements[1:-1]: _e.color=(1.0,0.30,0.005,1)
                n.color_ramp.elements[-1].color=(0.80,0.10,0.0,1)
    set_bsdf(M['hot'], emit_str=4.0); set_bsdf(M['hot2'], emit_str=7.0)
    # ---- battery steel neutral, band deep teal (not mint toy)
    _set_base(M['steel'], (0.52,0.54,0.57)); set_bsdf(M['steel'], rough=0.36, metal=1.0)
    _set_base(M['alu'], (0.40,0.42,0.45))
    band=M['band']
    for n in band.node_tree.nodes:
        if n.type=='VALTORGB' and n.location.y>400:
            n.color_ramp.elements[0].color=(0.008,0.16,0.24,1)
            n.color_ramp.elements[-1].color=(0.10,0.42,0.52,1)
    _set_base(M['bin'], (0.03,0.28,0.34)); _set_base(M['binIn'], (0.02,0.16,0.20))
    _set_base(M['pcb'], (0.01,0.26,0.10))
    # ---- room natural saturated: deepen + saturate albedos
    room={'Wall':((0.62,0.54,0.42),1.15),'Sofa':((0.10,0.22,0.30),1.25),
          'Floor':((0.26,0.15,0.08),1.2),'Wood':((0.30,0.17,0.09),1.2),
          'WoodDark':((0.12,0.07,0.04),1.15),'Rug':((0.55,0.44,0.32),1.15),
          'Curtain':((0.58,0.52,0.44),1.1),'Chair':((0.45,0.23,0.13),1.2),
          'Pillow1':((0.62,0.40,0.14),1.25),'Pillow2':((0.36,0.44,0.30),1.2),
          'Throw':((0.52,0.48,0.40),1.1),'Book1':((0.38,0.05,0.05),1.2),
          'Book2':((0.05,0.14,0.30),1.2),'Leaf':((0.04,0.22,0.05),1.25)}
    for nm,(rgb,sat) in room.items():
        m=bpy.data.materials.get(nm)
        if m: _set_base(m,rgb); _hsv_boost(m, sat=sat*COLOR['sat']/1.18, val=1.0)
    for nm in ('EB_Backdrop','EB_Backdrop2'):
        m=bpy.data.materials.get(nm)
        if m: _hsv_boost(m, sat=1.25, val=0.72)
    print("COLOR FIX",COLOR_VARIANT,COLOR,flush=True)

def light_balance():
    """Scale stacked lights down + neutralise white balance (warm key, neutral fill)."""
    ext=COLOR['ext']
    plan={ # name: (energy or None=scale by ext, color)
      'Window_Light':(150*ext/0.42,(1.0,0.95,0.88)),
      'Ceiling_Fill':(30*ext/0.42,(1.0,0.94,0.86)),
      'Front_Fill':(16*ext/0.42,(1.0,0.96,0.92)),
      'Lamp_Light':(14*ext/0.42,(1.0,0.84,0.64)),
      'EB_WarmKey':(42*ext/0.42,(1.0,0.86,0.70)),
      'EB_WarmFill':(13*ext/0.42,(1.0,0.92,0.82)),
      'EB_Rim':(30*ext/0.42,(1.0,0.88,0.72)),
      'EB_TopSoft':(9*ext/0.42,(1.0,0.95,0.90)),
      'EAR_Key':(7,(1.0,0.90,0.80)),'EAR_Fill':(4.5,(1.0,0.86,0.78)),
      'EAR_Rim':(7,(1.0,0.82,0.68)),'EAR_Fire':(3.5,(1.0,0.42,0.12)),
      'CUT_Key':(7,(1.0,0.92,0.84)),'CUT_Fill':(5,(0.92,0.96,1.0)),
      'BAT_Key':(6.5,(1.0,0.92,0.84)),'BAT_Fill':(5,(0.92,0.96,1.0)),
      'BAT_Fire':(11,(1.0,0.42,0.12)),
    }
    for name,(energy,col) in plan.items():
        ob=bpy.data.objects.get(name)
        if ob and ob.type=='LIGHT':
            ob.data.energy=energy; ob.data.color=col
    print("LIGHT BALANCE ext",ext,flush=True)

# ---------------------------------------------------------------- geometry helpers
def loft(name, pts, radii, material, coll=None, seg=36, cap0=True, cap1=True, ridge=0.0, ridge_n=9, flip=False, theta=(0,TAU)):
    """Loft elliptical rings along a path. pts/radii lists; radii=(rx,ry) in ring plane.
    Ring plane from path tangent (parallel transport via common._frames)."""
    P = [Vector(p) for p in pts]; frames = C._frames(P); V = []; F = []
    t0, t1 = theta; closed = abs((t1-t0)-TAU) < 1e-6
    nseg = seg if closed else seg
    for i,(p,(t,n,b)) in enumerate(zip(P,frames)):
        rx, ry = radii[i] if hasattr(radii[i],'__len__') else (radii[i],radii[i])
        for k in range(nseg if closed else nseg+1):
            a = t0 + (t1-t0)*(k/nseg)
            rr = 1.0 + ridge*math.sin(a*ridge_n + i*0.7)
            V.append(p + n*(math.cos(a)*rx*rr) + b*(math.sin(a)*ry*rr))
    cols = nseg if closed else nseg+1
    for i in range(len(P)-1):
        for k in range(nseg):
            k2 = (k+1) % cols if closed else k+1
            a=i*cols+k; bb=i*cols+k2; F.append((a,bb,bb+cols,a+cols) if not flip else (a,a+cols,bb+cols,bb))
    if cap0 and closed: F.append(tuple(reversed(range(cols))) if not flip else tuple(range(cols)))
    if cap1 and closed:
        base=(len(P)-1)*cols
        F.append(tuple(base+k for k in range(cols)) if not flip else tuple(reversed([base+k for k in range(cols)])))
    return C.mesh_obj(name, V, F, (0,0,0), material, coll)

def lathe(name, profile, material, coll=None, seg=40, loc=(0,0,0), ridge=0.0, caps=True, flip=False):
    """profile=[(r,z),...] revolved about Z. Direct rings (NOT loft/_frames: profiles with
    duplicate z at flat ends make _frames pick N=Z and collapse the mesh to the axis)."""
    V=[]; F=[]
    for i,(r,z) in enumerate(profile):
        r=max(r,0.0001)
        for k in range(seg):
            a=TAU*k/seg; rr=r*(1.0+ridge*math.sin(a*9+i*0.7))
            V.append(Vector((math.cos(a)*rr, math.sin(a)*rr, z)))
    for i in range(len(profile)-1):
        for k in range(seg):
            k2=(k+1)%seg; a=i*seg+k; bb=i*seg+k2
            F.append((a,a+seg,bb+seg,bb) if not flip else (a,bb,bb+seg,a+seg))
    if caps:
        F.append(tuple(range(seg)) if not flip else tuple(reversed(range(seg))))
        base=(len(profile)-1)*seg
        F.append(tuple(reversed([base+k for k in range(seg)])) if not flip else tuple(base+k for k in range(seg)))
    ob=C.mesh_obj(name,V,F,(0,0,0),material,coll)
    ob.location=loc; return ob

def tube(name, pts, radii, material, coll=None, sides=16, per=5):
    P = C.resample([Vector(p) for p in pts], per)
    if hasattr(radii,'__len__'):
        rr=[]
        for i in range(len(P)):
            u=i/(len(P)-1)*(len(radii)-1); j=min(int(u),len(radii)-2); rr.append(C.lerp(radii[j],radii[j+1],u-j))
    else: rr=[radii]*len(P)
    return C.tube_obj(name, P, rr, material, sides=sides, coll=coll)

def blob(name, loc, scale, material, coll=None, seed=1, rough_amp=0.16):
    bm=bmesh.new(); bmesh.ops.create_uvsphere(bm,u_segments=36,v_segments=24,radius=1.0)
    for v in bm.verts:
        d=v.co.normalized()
        n=math.sin(d.x*5.1+seed)*math.sin(d.y*4.3+seed*2)*math.sin(d.z*6.2+seed)
        v.co = d*(1.0+rough_amp*n)
    bmesh.ops.scale(bm, vec=Vector(scale), verts=bm.verts)
    return C._obj(name,bm,loc,material,coll,True)

def disc_wavy(name, loc, r, thick, material, coll=None, wave=0.06, rot=(0,0,0)):
    """Layer disc with wavy torn edge (battery separator/electrode)."""
    seg=64; V=[];F=[]
    for zz in (-thick/2, thick/2):
        for k in range(seg):
            a=TAU*k/seg; rr=r*(1+wave*math.sin(a*7+loc[0]*10)+wave*0.5*math.sin(a*13))
            V.append(Vector((math.cos(a)*rr, math.sin(a)*rr, zz)))
    for k in range(seg):
        k2=(k+1)%seg; F.append((k,k2,k2+seg,k+seg))
    F.append(tuple(reversed(range(seg)))); F.append(tuple(seg+k for k in range(seg)))
    ob=C.mesh_obj(name,V,F,loc,material,coll); ob.rotation_euler=rot; return ob

def parent(ob, par):
    ob.parent=par; return ob
def empty(name, loc, coll=None, rot=(0,0,0)):
    e=bpy.data.objects.new(name,None); e.location=loc; e.rotation_euler=rot; C.link(e,coll); return e
def hide(ob, h=True):
    ob.hide_render=h; ob.hide_viewport=h
    for ch in ob.children_recursive: ch.hide_render=h; ch.hide_viewport=h

# ---------------------------------------------------------------- earbud (detailed)
def build_earbud(prefix, coll, scale=1.0, cutaway=False, swollen=False, hot=0.0):
    """Earbud local space: tip toward +Z? No: nozzle +X, stem down -Z, front -Y.
    Overall ~0.062 tall at scale1. Returns root empty; parts parented."""
    root = empty(prefix+"_root",(0,0,0),coll)
    s=scale; parts=[]
    def add(ob): parent(ob,root); parts.append(ob); return ob
    bulge = 1.22 if swollen else 1.0
    # main bulb: loft along X from nozzle base to back dome
    prof=[(-0.016,0.004),(-0.014,0.0105),(-0.008,0.0135),(0.0,0.0148),(0.007,0.0138),(0.012,0.0115),(0.0155,0.0075),(0.017,0.0025)]
    pts=[Vector((x*s,0,(0.012+ (0.002 if swollen else 0))*s)) for x,r in prof]
    radii=[(r*s*bulge, r*s*0.92*bulge) for x,r in prof]
    th=(math.pi*0.55, math.pi*1.95) if cutaway else (0,TAU)   # open front (-Y side) for cutaway
    add(loft(prefix+"_bulb",pts,radii,M['shell'],coll,seg=44,theta=th,ridge=0.004,ridge_n=24))
    if cutaway:  # inner shell lip
        add(loft(prefix+"_bulbInner",pts,[(rx*0.93,ry*0.93) for rx,ry in radii],M['shell2'],coll,seg=44,theta=th,flip=True))
    # nozzle + silicone tip (mushroom lathe, bore)
    noz=[Vector((x*s,0,0.012*s)) for x in (-0.015,-0.019,-0.022)]
    add(loft(prefix+"_nozzle",noz,[(0.0052*s,0.0052*s)]*3,M['shell'],coll,seg=32))
    tip_prof=[(0.0042,-0.004),(0.0062,-0.002),(0.0074,0.001),(0.0072,0.004),(0.0056,0.0065),(0.0040,0.0075),(0.0034,0.0060),(0.0032,0.002)]
    tip=lathe(prefix+"_tip",[(r*s,z*s) for r,z in tip_prof],M['silicone'],coll,seg=40)
    tip.rotation_euler=(0,math.radians(-90),0); tip.location=(-0.020*s,0,0.012*s); add(tip)
    # speaker grille: dark disc + real tiny holes (small dark cylinders in hex grid)
    gr=lathe(prefix+"_grille",[(0.0005,0),(0.0036*s,0),(0.0036*s,0.0008*s),(0.0005,0.0008*s)],M['dark'],coll,seg=28)
    gr.rotation_euler=(0,math.radians(-90),0); gr.location=(-0.0225*s,0,0.012*s); add(gr)
    for i in range(19):
        a=i*2.399; rr=0.0028*s*math.sqrt(i/19)
        h=lathe(prefix+f"_gh{i}",[(0.00045*s,0),(0.00045*s,0.0012*s)],M['shell2'],coll,seg=8)
        h.rotation_euler=(0,math.radians(-90),0)
        h.location=(-0.0232*s, math.cos(a)*rr, 0.012*s+math.sin(a)*rr); add(h)
    # stem: tapered loft downward, slight curve
    stem_pts=[Vector((0.006*s,0,0.006*s)),Vector((0.0075*s,0,-0.006*s)),Vector((0.008*s,0,-0.018*s)),
              Vector((0.008*s,0,-0.030*s)),Vector((0.0078*s,0,-0.038*s))]
    stem_r=[(0.0082*s*bulge,0.0072*s*bulge),(0.0068*s*bulge,0.0058*s*bulge),(0.0060*s*bulge,0.0052*s*bulge),
            (0.0058*s*bulge,0.0050*s*bulge),(0.0048*s,0.0042*s)]
    add(loft(prefix+"_stem",stem_pts,stem_r,M['shell'],coll,seg=36,theta=th,ridge=0.005,ridge_n=20))
    # seam ring where bulb halves meet + stem end cap ring
    seam=tube(prefix+"_seam",[Vector((0.0125*s,math.cos(a)*0.0118*s*bulge,0.012*s+math.sin(a)*0.0108*s*bulge)) for a in [i*TAU/24 for i in range(25)]],
              0.00045*s,M['shell2'],coll,sides=8,per=1); add(seam)
    # charging contacts: two gold discs on stem front + mic hole + LED
    for i,dz in enumerate((-0.026,-0.032)):
        c=lathe(prefix+f"_contact{i}",[(0.0004,0),(0.0016*s,0),(0.0016*s,0.0007*s),(0.0004,0.0007*s)],M['gold'],coll,seg=20)
        c.rotation_euler=(math.radians(90),0,0); c.location=(0.008*s,-0.0052*s*bulge,dz*s); add(c)
    mic=lathe(prefix+"_mic",[(0.0008*s,0),(0.0008*s,0.001*s)],M['dark'],coll,seg=12)
    mic.rotation_euler=(0,0,0); mic.location=(0.0078*s,0,-0.0395*s); add(mic)
    led=blob(prefix+"_led",(0.008*s,-0.0058*s,-0.014*s),(0.0011*s,0.0006*s,0.0011*s),M['led'],coll,seed=3,rough_amp=0.02); add(led)
    if swollen:  # seam split: dark crack tube along bulb + lifted lip
        crack=[Vector((x*s,-0.0132*s,0.012*s+0.004*s*math.sin(x*300))) for x in (-0.010,-0.004,0.003,0.010)]
        add(tube(prefix+"_crack",crack,0.0009*s,M['dark'],coll,sides=8))
    if hot>0:  # glowing core visible through seam/crack + heat tint shell patch
        core=blob(prefix+"_hotcore",(0.004*s,0,0.002*s),(0.009*s,0.008*s,0.016*s),M['hot'] if hot<0.7 else M['hot2'],coll,seed=5,rough_amp=0.1)
        add(core)
    if cutaway:
        # driver: cone diaphragm + copper voice coil + magnet
        dia=lathe(prefix+"_driver",[(0.001,0),(0.004,0.002),(0.0075,0.005),(0.0085,0.006)],M['dark'],coll,seg=36)
        dia.scale=(s,s,s); dia.rotation_euler=(0,math.radians(90),0); dia.location=(-0.010*s,0,0.012*s); add(dia)
        coil=tube(prefix+"_coil",[Vector((-0.004*s,math.cos(a)*0.0035*s,0.012*s+math.sin(a)*0.0035*s)) for a in [i*TAU/28 for i in range(29)]],
                  0.0011*s,M['copper'],coll,sides=8,per=1); add(coil)
        mag=lathe(prefix+"_magnet",[(0.0005,-0.002),(0.005,-0.002),(0.005,0.002),(0.0005,0.002)],M['steel'],coll,seg=32)
        mag.scale=(s,s,s); mag.rotation_euler=(0,math.radians(90),0); mag.location=(-0.001*s,0,0.012*s); add(mag)
        # PCB in stem with chips + pins + traces (thin copper tubes)
        pcb=loft(prefix+"_pcb",[Vector((0.0078*s,0,z*s)) for z in (0.002,-0.012,-0.026)],
                 [(0.0042*s,0.0012*s)]*3,M['pcb'],coll,seg=24); add(pcb)
        for i,(dz,w) in enumerate(((-0.004,0.004),(-0.013,0.003),(-0.021,0.0035))):
            chip=C.box(prefix+f"_chip{i}",(w*s,0.0016*s,0.005*s),(0.0078*s,-0.0018*s,dz*s),M['chip'],coll,bevel=0.0004*s)
            add(chip)
            for p in range(6):
                pin=C.box(prefix+f"_pin{i}_{p}",(0.0005*s,0.0006*s,0.0008*s),
                          (0.0078*s+(p-2.5)*0.0009*s,-0.0028*s,(dz-0.0032)*s),M['gold'],coll)
                add(pin)
        for i in range(4):
            add(tube(prefix+f"_trace{i}",[Vector(((0.0055+i*0.0016)*s,-0.0014*s,0.0)),Vector(((0.0055+i*0.0016)*s,-0.0014*s,-0.024*s))],
                     0.00028*s,M['copper'],coll,sides=6,per=1))
        # coin battery inside bulb/stem junction, layered
        bat=build_battery(prefix+"_bat",coll,scale=s*0.34,hot=hot)
        bat.location=(0.0078*s,0,-0.010*s); bat.rotation_euler=(0,0,0); add(bat)
    root.scale=(1,1,1)
    return root

def build_battery(prefix, coll, scale=1.0, hot=0.0, exploded=0.0, swollen=False):
    """Coin cell. FIX: steel can always reads first. Exploded = bottom cup + neat flat
    layers stacked above it + cap on top (no floating hoops/helix). Swollen = bulging
    closed can, domed top, glowing cracks on the can wall, layers hidden inside."""
    root=empty(prefix+"_root",(0,0,0),coll); s=scale
    def add(ob): parent(ob,root); return ob
    Rr=0.0175
    if exploded>0.5:
        # bottom steel cup (open top)
        cup=[(0.001,-0.010),(0.013,-0.010),(0.0165,-0.007),(Rr,-0.002),(Rr,0.004),(0.0168,0.005)]
        add(lathe(prefix+"_cup",[(r*s,z*s) for r,z in cup],M['steel'],coll,seg=48,flip=True))
        add(lathe(prefix+"_band",[(0.0177*s,-0.006*s),(0.0177*s,0.001*s)],M['band'],coll,seg=48,caps=False,flip=True))
        # neat flat layer stack rising out of the cup
        layers=[(M['cathode'],'cath'),(M['sep'],'sep1'),(M['anode'],'an'),(M['sep'],'sep2'),(M['copper'],'cu'),(M['sep'],'sep3'),(M['alu'],'al')]
        for i,(mm,nm) in enumerate(layers):
            z=(0.007+i*0.0042*exploded)*s
            add(disc_wavy(prefix+"_"+nm,(0,0,z),0.0148*s,0.0011*s,mm,coll,wave=0.012))
        ztop=(0.007+7*0.0042*exploded)*s
        # tabs from top layers, short and attached
        for i,(mm,dx) in enumerate(((M['alu'],-0.009),(M['copper'],0.009))):
            add(C.box(prefix+f"_tab{i}",(0.0035*s,0.0012*s,0.006*s),(dx*s,0,ztop+0.001*s),mm,coll,bevel=0.0005*s))
        # cap assembly floating just above stack: rim ring ATTACHED to cap disc + terminal
        add(lathe(prefix+"_capRim",[(0.0168*s,ztop+0.006*s),(Rr*s,ztop+0.010*s),(0.0160*s,ztop+0.013*s)],M['steel'],coll,seg=48,flip=True))
        add(lathe(prefix+"_cap",[(0.001,ztop+0.0125*s),(0.011*s,ztop+0.0125*s),(0.012*s,ztop+0.015*s),(0.001,ztop+0.015*s)],M['alu'],coll,seg=40))
        add(lathe(prefix+"_gasket",[(0.0135*s,ztop+0.0115*s),(0.0135*s,ztop+0.013*s)],M['dark'],coll,seg=40,caps=False))
        if hot>0:
            add(blob(prefix+"_hotcore",(0,0,0.004*s),(0.010*s,0.010*s,0.005*s),M['hot'],coll,seed=8,rough_amp=0.1))
        return root
    # closed can (normal or swollen-bulging)
    if swollen:
        prof=[(0.001,-0.011),(0.013,-0.011),(0.0185,-0.008),(0.0210,-0.002),(0.0215,0.003),
              (0.0195,0.008),(0.0155,0.0115),(0.009,0.0135),(0.001,0.0140)]  # bulged wall + domed top
    else:
        prof=[(0.001,-0.010),(0.014,-0.010),(0.017,-0.007),(Rr,-0.002),(Rr,0.005),(0.016,0.0085),(0.011,0.010),(0.001,0.010)]
    add(lathe(prefix+"_can",[(r*s,z*s) for r,z in prof],M['steel'],coll,seg=52,flip=True))
    bw=0.0217 if swollen else 0.0177
    add(lathe(prefix+"_band",[(bw*s,-0.002*s),(bw*s,0.005*s)],M['band'],coll,seg=52,caps=False,flip=True))
    # crimp groove ring hugging the can + top cap + centre terminal nub
    cr=0.0198 if swollen else 0.0168
    add(tube(prefix+"_crimp",[Vector((math.cos(a)*cr*s,math.sin(a)*cr*s,(0.0085 if swollen else 0.0075)*s)) for a in [i*TAU/36 for i in range(37)]],
             0.0011*s,M['alu'],coll,sides=8,per=1))
    add(lathe(prefix+"_cap",[(0.001,0.0128*s),(0.010*s,0.0128*s),(0.011*s,0.0145*s),(0.001,0.0145*s)],M['alu'],coll,seg=40))
    add(lathe(prefix+"_term",[(0.001,0.0145*s),(0.0045*s,0.0145*s),(0.0045*s,0.0165*s),(0.001,0.0165*s)],M['steel'],coll,seg=28))
    # short tabs out the top
    for i,(mm,dx) in enumerate(((M['alu'],-0.009),(M['copper'],0.009))):
        add(C.box(prefix+f"_tab{i}",(0.0035*s,0.0012*s,0.006*s),(dx*s,0,0.0125*s),mm,coll,bevel=0.0005*s))
    if swollen:
        # glowing cracks ON the bulged can wall (dark split + emissive core line)
        for ci,a0 in enumerate((-2.25,-1.6,-0.95)):
            pts=[]
            for k in range(7):
                a=a0+k*0.16; z=(-0.004+k*0.0018+0.0012*math.sin(k*2.4))*s
                rr=(0.0213-0.0012*abs(k-3))*s
                pts.append(Vector((math.cos(a)*rr,math.sin(a)*rr,z)))
            add(tube(prefix+f"_crackD{ci}",pts,0.0016*s,M['dark'],coll,sides=8,per=1))
            add(tube(prefix+f"_crackG{ci}",[p*1.005 for p in pts],0.0008*s,M['hot2'],coll,sides=8,per=1))
    if hot>0 and not swollen:
        add(blob(prefix+"_hotcore",(0,0,0),(0.009*s,0.009*s,0.006*s),M['hot'],coll,seed=8,rough_amp=0.1))
    return root

# ---------------------------------------------------------------- ear interior
def build_ear(coll, origin):
    """Canal along +X from x=-0.42 (entry) to eardrum x=0.22; ossicles+cochlea beyond.
    Returns dict of groups for visibility toggling."""
    O=Vector(origin); g={}
    # canal wall: curved tube, ridged, viewed from front cutaway (theta open toward -Y camera)
    pts=[]; radii=[]
    for i in range(15):
        u=i/14; x=-0.44+u*0.68
        pts.append(O+Vector((x, 0.03*math.sin(u*2.6), 0.035*math.sin(u*3.4+0.4))))
        r=0.115-0.035*u+0.008*math.sin(u*22)
        radii.append((r, r*0.94))
    canal=loft("EAR_Canal",pts,radii,M['skin'],coll,seg=48,theta=(math.pi*0.88,math.pi*2.12),ridge=0.02,ridge_n=14,flip=True)
    g['canal']=canal
    # outer flesh mass around canal (cut block with wavy surface)
    flesh=blob("EAR_Flesh",O+Vector((0.02,0.30,0)),(0.52,0.15,0.34),M['skin2'],coll,seed=4,rough_amp=0.10)
    g['flesh']=flesh
    # wax blobs + canal hairs
    waxes=[]
    for i in range(14):
        u=R.random(); x=-0.36+u*0.5; a=R.uniform(0,TAU)
        w=blob(f"EAR_Wax{i}",O+Vector((x,math.cos(a)*0.085,math.sin(a)*0.08+0.02)),(0.02,0.014,0.014),M['wax'],coll,seed=i,rough_amp=0.12)
        waxes.append(w)
    g['wax']=waxes
    hairs=[]
    for i in range(26):
        u=R.random()*0.45; x=-0.42+u*0.6; a=R.uniform(-0.6,2.4)
        base=O+Vector((x,math.cos(a)*0.10,math.sin(a)*0.095))
        tip=base+Vector((0.03,-math.cos(a)*0.035,-math.sin(a)*0.035))
        hairs.append(tube(f"EAR_Hair{i}",[base,(base+tip)/2+Vector((0.008,0,0.006)),tip],0.0016,M['dark'],coll,sides=5))
    g['hairs']=hairs
    # REALISM: raised vein network on the canal wall (dark red wavy tubes, wet coat)
    vein_mat=mat('EB_Vein',(0.16,0.02,0.025),0.24,coat=0.85,coat_rough=0.18,sss=0.5)
    veins_list=[]
    for i in range(12):
        a0=R.uniform(-0.85,0.85); pts=[]
        for k in range(9):
            u=k/8; x=-0.40+u*0.60; a=a0+0.35*math.sin(u*5+i)
            r=0.094-0.026*u
            pts.append(O+Vector((x,math.cos(a)*r,math.sin(a)*r*0.94+0.02)))
        veins_list.append(tube(f"EAR_Vein{i}",pts,[0.0015+0.0009*math.sin(k/8*math.pi) for k in range(9)],
                               vein_mat,coll,sides=8,per=2))
    g['veins']=veins_list
    # pinna at entry: helix spiral tube + concha bowl
    helix=[]
    for i in range(40):
        a=i/39*TAU*1.25; rr=0.20-0.055*(i/39)
        helix.append(O+Vector((-0.50+0.03*math.sin(a*2), math.cos(a)*rr*0.82, math.sin(a)*rr+0.02)))
    g['pinna']=tube("EAR_PinnaHelix",helix,[0.035-0.012*(i/39) for i in range(40)],M['skin'],coll,sides=18,per=2)
    concha=lathe("EAR_Concha",[(0.001,-0.05),(0.07,-0.035),(0.13,-0.01),(0.17,0.03),(0.185,0.07)],M['skin'],coll,seg=44)
    concha.rotation_euler=(0,math.radians(90),0); concha.location=O+Vector((-0.50,0,0.02)); g['concha']=concha
    lobe=blob("EAR_Lobe",O+Vector((-0.50,0.02,-0.24)),(0.055,0.075,0.10),M['skin'],coll,seed=6,rough_amp=0.06); g['lobe']=lobe
    # eardrum: cone membrane + radial fibres + rim ring + malleus handle
    drum_c=O+Vector((0.26,0.015,0.01))
    drum=lathe("EAR_Drum",[(0.001,-0.045),(0.045,-0.030),(0.085,-0.012),(0.108,0.004),(0.112,0.012)],M['drum'],coll,seg=48,ridge=0.008)
    drum.rotation_euler=(0,math.radians(-90),0); drum.location=drum_c; g['drum']=drum
    rim=tube("EAR_DrumRim",[drum_c+Vector((0.004,math.cos(a)*0.110,math.sin(a)*0.110)) for a in [i*TAU/36 for i in range(37)]],
             0.008,M['skin2'],coll,sides=10,per=1); g['rim']=rim
    fibres=[]
    for i in range(18):
        a=i/18*TAU
        fibres.append(tube(f"EAR_DrumFibre{i}",[drum_c+Vector((-0.042,0,0)),
            drum_c+Vector((-0.018,math.cos(a)*0.06,math.sin(a)*0.06)),
            drum_c+Vector((0.002,math.cos(a)*0.106,math.sin(a)*0.106))],0.0018,M['bone'],coll,sides=5))
    g['fibres']=fibres
    # ossicles: malleus (head+handle), incus (body+2 legs), stapes (arch+footplate)
    oss=[]
    mal_head=blob("EAR_MalleusHead",O+Vector((0.34,0.03,0.10)),(0.035,0.032,0.045),M['bone'],coll,seed=2,rough_amp=0.08); oss.append(mal_head)
    oss.append(tube("EAR_MalleusHandle",[O+Vector((0.325,0.025,0.075)),O+Vector((0.285,0.018,0.035)),drum_c+Vector((-0.038,0,0))],
                    [0.011,0.009,0.006],M['bone'],coll,sides=14))
    inc=blob("EAR_Incus",O+Vector((0.42,0.035,0.115)),(0.042,0.036,0.040),M['bone'],coll,seed=3,rough_amp=0.08); oss.append(inc)
    oss.append(tube("EAR_IncusLong",[O+Vector((0.43,0.03,0.09)),O+Vector((0.455,0.025,0.03)),O+Vector((0.475,0.02,-0.005))],
                    [0.010,0.008,0.007],M['bone'],coll,sides=12))
    oss.append(tube("EAR_IncusShort",[O+Vector((0.44,0.04,0.13)),O+Vector((0.50,0.05,0.14))],[0.009,0.006],M['bone'],coll,sides=12))
    # stapes arch: two crura + footplate
    for i,dy in enumerate((-0.022,0.022)):
        oss.append(tube(f"EAR_StapesCrus{i}",[O+Vector((0.478,0.02+dy*0.3,-0.008)),O+Vector((0.515,0.02+dy,-0.02)),O+Vector((0.545,0.02+dy*0.8,-0.028))],
                        [0.006,0.005,0.005],M['bone'],coll,sides=10))
    oss.append(tube("EAR_StapesHead",[O+Vector((0.472,0.02,-0.006)),O+Vector((0.49,0.02,-0.012))],[0.010,0.008],M['bone'],coll,sides=12))
    foot=lathe("EAR_StapesFoot",[(0.001,-0.004),(0.020,-0.004),(0.026,0.0),(0.020,0.004),(0.001,0.004)],M['bone'],coll,seg=28)
    foot.rotation_euler=(0,math.radians(90),0); foot.location=O+Vector((0.552,0.02,-0.028)); foot.scale=(1,1.4,1); oss.append(foot)
    g['ossicles']=oss
    # cochlea: tapered spiral tube (2.5 turns) + window + nerve bundle
    spiral=[]
    for i in range(70):
        u=i/69; a=u*TAU*2.5; rr=0.115*(1-u*0.72)
        spiral.append(O+Vector((0.60+0.05*u, 0.02+math.cos(a)*rr, -0.03+math.sin(a)*rr)))
    g['cochlea']=tube("EAR_Cochlea",spiral,[0.034*(1-0.55*(i/69)) for i in range(70)],M['cochlea'],coll,sides=20,per=1)
    nerves=[]
    for i in range(7):
        nerves.append(tube(f"EAR_Nerve{i}",[O+Vector((0.63,0.02+(i-3)*0.012,-0.03+(i%3-1)*0.012)),
            O+Vector((0.78,0.05+(i-3)*0.02,-0.01)),O+Vector((0.95,0.09+(i-3)*0.026,0.03))],
            0.006,M['nerve'],coll,sides=8))
    g['nerves']=nerves
    # semicircular canals: 3 loops
    loops=[]
    for i,(rx,rz,ph) in enumerate(((0.09,0.09,0),(0.075,0.10,1.2),(0.10,0.07,2.4))):
        pts=[O+Vector((0.60+math.cos(a+ph)*rx*0.4, 0.10+math.cos(a)*rx, 0.10+math.sin(a)*rz)) for a in [j*TAU/28 for j in range(29)]]
        loops.append(tube(f"EAR_Semi{i}",pts,0.013,M['cochlea'],coll,sides=12,per=1))
    g['semi']=loops
    return g

def flames(coll, center, n=16, spread=0.09, height=0.22, seed=1):
    rnd=random.Random(seed); out=[]
    for i in range(n):
        a=rnd.uniform(0,TAU); rr=spread*math.sqrt(rnd.random())
        loc=Vector(center)+Vector((math.cos(a)*rr,math.sin(a)*rr*0.7,0))
        h=height*rnd.uniform(0.55,1.25); w=0.030*rnd.uniform(0.7,1.3)*(height/0.22)
        prof=[(0.001,0),(w*0.9,h*0.18),(w,h*0.42),(w*0.55,h*0.72),(w*0.18,h*0.92),(0.001,h)]
        f=lathe(f"FLAME_{seed}_{i}",prof,M['flameY'] if i%3==0 else M['flame'],coll,seg=20,ridge=0.12)
        f.location=loc; f.rotation_euler=(rnd.uniform(-0.18,0.18),rnd.uniform(-0.18,0.18),0)
        out.append(f)
    for i in range(22):  # sparks
        a=rnd.uniform(0,TAU); rr=spread*1.5*math.sqrt(rnd.random())
        sp=blob(f"SPARK_{seed}_{i}",Vector(center)+Vector((math.cos(a)*rr,math.sin(a)*rr*0.7,rnd.uniform(0,height*1.15))),
                (0.004,0.004,0.004),M['spark'],coll,seed=i,rough_amp=0.05)
        out.append(sp)
    return out

def smoke(coll, center, n=7, scale=0.05, seed=2):
    rnd=random.Random(seed); out=[]
    for i in range(n):
        loc=Vector(center)+Vector((rnd.uniform(-0.03,0.05)*i*0.4, rnd.uniform(-0.02,0.02), i*scale*1.15))
        out.append(blob(f"SMOKE_{seed}_{i}",loc,(scale*(0.7+i*0.16),)*3,M['smoke'],coll,seed=seed+i,rough_amp=0.35))
    return out

def build_bin(coll, loc):
    root=empty("BIN_root",loc,coll)
    def add(o): parent(o,root); return o
    prof=[(0.001,0.0),(0.105,0.0),(0.125,0.02),(0.135,0.16),(0.145,0.30),(0.155,0.36)]
    add(lathe("BIN_Body",prof,M['bin'],coll,seg=44,ridge=0.018,flip=True,caps=False))  # open mouth, no top cap disc
    add(tube("BIN_Rim",[Vector((math.cos(a)*0.156,math.sin(a)*0.156,0.365)) for a in [i*TAU/36 for i in range(37)]],
             0.012,M['bin'],coll,sides=12,per=1))
    add(lathe("BIN_Liner",[(0.13,0.30),(0.148,0.355),(0.152,0.385),(0.14,0.39)],M['dark'],coll,seg=40,ridge=0.05,flip=True,caps=False))
    add(lathe("BIN_InnerDark",[(0.001,0.235),(0.125,0.235)],M['dark'],coll,seg=36))  # deep inside: open mouth reads
    for i in range(12):  # vertical ribs
        a=i/12*TAU
        add(tube(f"BIN_Rib{i}",[Vector((math.cos(a)*0.128,math.sin(a)*0.128,0.03)),
            Vector((math.cos(a)*0.140,math.sin(a)*0.140,0.18)),Vector((math.cos(a)*0.150,math.sin(a)*0.150,0.33))],
            0.006,M['bin'],coll,sides=8))
    pedal=C.box("BIN_Pedal",(0.11,0.07,0.018),(0,-0.155,0.035),M['dark'],coll,bevel=0.006); add(pedal)
    # lid OPEN, hinged at the back rim (+Y, away from camera), leaning back
    lid=lathe("BIN_Lid",[(0.001,-0.012),(0.10,-0.012),(0.145,-0.004),(0.158,0.008),(0.150,0.018),(0.10,0.026),(0.001,0.028)],
              M['bin'],coll,seg=44,ridge=0.01,flip=True)
    lid.location=(0,0.255,0.450); lid.rotation_euler=(math.radians(124),0,0); add(lid)
    add(tube("BIN_LidHinge",[Vector((-0.07,0.152,0.372)),Vector((0.07,0.152,0.372))],0.011,M['dark'],coll,sides=10,per=1))
    return root

def build_case(coll, loc, open_lid=True):
    """Charging case: rounded pebble body, lid, hinge, wells, LED, USB-C port."""
    root=empty("CASE_root",loc,coll)
    def add(o): parent(o,root); return o
    body=blob("CASE_Body",(0,0,0.028),(0.052,0.040,0.030),M['shell'],coll,seed=7,rough_amp=0.015); add(body)
    top=blob("CASE_TopPlate",(0,0,0.052),(0.046,0.034,0.010),M['shell2'],coll,seed=8,rough_amp=0.02); add(top)
    for i,dx in enumerate((-0.024,0.024)):  # earbud wells
        well=lathe(f"CASE_Well{i}",[(0.001,-0.016),(0.013,-0.014),(0.016,-0.004),(0.0165,0.002)],M['dark'],coll,seg=32)
        well.location=(dx,0,0.058); add(well)
        for j in range(2):
            pin=lathe(f"CASE_Pin{i}_{j}",[(0.0018,0),(0.0018,0.004)],M['gold'],coll,seg=10)
            pin.location=(dx+(j-0.5)*0.008,0.006,0.046); add(pin)
    lid=blob("CASE_Lid",(0,0.045,0.085),(0.052,0.038,0.026),M['shell'],coll,seed=9,rough_amp=0.015)
    lid.rotation_euler=(math.radians(-52) if open_lid else 0,0,0); add(lid)
    hinge=tube("CASE_Hinge",[Vector((-0.03,0.038,0.055)),Vector((0.03,0.038,0.055))],0.006,M['steel'],coll,sides=12,per=1); add(hinge)
    led=blob("CASE_LED",(0,-0.0395,0.032),(0.003,0.0015,0.003),M['led'],coll,seed=1,rough_amp=0.02); add(led)
    port=C.box("CASE_USBC",(0.016,0.004,0.006),(0,0.039,0.018),M['dark'],coll,bevel=0.002); add(port)
    return root

# ---------------------------------------------------------------- man pose
def setup_man():
    arm=bpy.data.objects["Man_rig"]; body=bpy.data.objects["Man_body"]
    L=C.layout(C.load_measures()); P=arm.pose.bones
    for pb in P:
        for c in list(pb.constraints): pb.constraints.remove(c)
        pb.matrix_basis.identity()
    arm.location=(0,0,0); arm.rotation_euler=(0,0,0); C.update()
    foot_rest={s:(arm.matrix_world@P["foot."+s].matrix).to_3x3().normalized() for s in ("L","R")}
    helpers=C.collection("Rig_Helpers"); TGT,ROT,POLE={},{},{}
    for s,sx in (("L",1),("R",-1)):
        for nm,d in (("IK_",TGT),("FootRot_",ROT),("IKPole_",POLE)):
            e=bpy.data.objects.new(nm+s,None); C.link(e,helpers); d[s]=e
        c=P["lowerleg02."+s].constraints.new("IK"); c.target=TGT[s]; c.pole_target=POLE[s]
        c.chain_count=4; c.use_stretch=False; c.use_tail=True
        cr=P["foot."+s].constraints.new("COPY_ROTATION"); cr.target=ROT[s]
        cr.owner_space="WORLD"; cr.target_space="WORLD"
        TGT[s].location=(L["stand"].x+sx*L["foot_x"],L["feet_y"],L["ankle"].z)
        ROT[s].rotation_euler=(C.Rz(sx*5.0)@foot_rest[s]).to_euler()
        POLE[s].location=(L["stand"].x+sx*0.14,L["stand"].y-1.2,0.45)
    arm.location=L["hip_seat"]-L["hip0"]; C.update()
    wp=lambda v: arm.matrix_world@v
    for s in ("L","R"):
        c=P["lowerleg02."+s].constraints[0]; best=None
        for a in range(-180,180,10):
            c.pole_angle=math.radians(a); C.update()
            k=wp(P["lowerleg01."+s].head); h=wp(P["upperleg01."+s].head)
            score=k.y+2*abs(k.x-h.x)-0.5*k.z
            if best is None or score<best[0]: best=(score,a)
        c.pole_angle=math.radians(best[1])
    return arm,body,L

POSE_BONES=None
def pose(arm,body,L,kind,expr="neutral",pitch=4,head_yaw=0):
    P=arm.pose.bones; seat=L["hip_seat"]; wp=lambda v: arm.matrix_world@v
    names=C.ARM_KEY_BONES+[f"{b}.{s}" for b in ("lowerarm02","wrist") for s in ("L","R")]+ \
        ["spine05","spine04","spine03","spine02","spine01","neck01","neck02","neck03","head","jaw"]+ \
        [f"finger{f}-{j}.{s}" for f in "12345" for j in (1,2,3) for s in ("L","R")]
    for n in names:
        if n in P: P[n].matrix_basis.identity()
    arm.location=seat-L["hip0"]; arm.rotation_euler=(0,0,0); C.update()
    C.rot_world(arm,P["spine05"],X,4); C.rot_world(arm,P["spine03"],X,3)
    C.rot_world(arm,P["neck02"],X,pitch*0.6); C.rot_world(arm,P["head"],X,pitch*0.4)
    if head_yaw: C.rot_world(arm,P["neck02"],Z,head_yaw)
    C.relaxed_hands(arm,twist=50,curl=0.7)
    C.pose_arms(arm,elbow=20,up_fwd=20,fore_fwd=32,out=0.14,fore_out=-0.02)
    # hands rest on thighs
    for s,sx in (("L",1),("R",-1)):
        C.reach_wrist(arm,s,Vector((seat.x+sx*0.17,seat.y-0.34,seat.z+0.07)),Vector((sx*0.5,-0.4,-0.7)),1.0)
    C.update()
    head_c=(wp(P["head"].head)+wp(P["head"].tail))/2
    eyes=(wp(P["eye.L"].head)+wp(P["eye.R"].head))/2
    # EAR FIX (Akash: earbuds not seated): measure the real ears from the MPFB 'ears'
    # vertex group on the evaluated (posed) mesh instead of a fixed head offset.
    # Fixed offset was ~38mm too far forward (toward cheek) and ~24mm too far out,
    # so the bulb floated in front of/below the pinna with the tip pointing at the cheek.
    ear_R=head_c+Vector((-0.076,0.002,-0.055)); ear_L=head_c+Vector((0.076,0.002,-0.055))
    try:
        gi=body.vertex_groups['ears'].index
        dg=bpy.context.evaluated_depsgraph_get(); eo=body.evaluated_get(dg); me=eo.to_mesh(); mw=eo.matrix_world
        pts=[]
        for v in me.vertices:
            for e in v.groups:
                if e.group==gi and e.weight>0.3: pts.append((mw@v.co,e.weight))
        for side,sgn in (('R',-1),('L',1)):
            sp=[(p,w) for p,w in pts if sgn*(p.x-head_c.x)>0]
            if sp:
                sw=sum(w for _,w in sp); cen=sum((p*w for p,w in sp),Vector((0,0,0)))/sw
                if side=='R': ear_R=cen
                else: ear_L=cen
        eo.to_mesh_clear()
        print("EAR_CENTERS R",tuple(round(v,4) for v in ear_R),"L",tuple(round(v,4) for v in ear_L),flush=True)
    except Exception as ex:
        print("EAR measure fallback:",ex,flush=True)
    wrist={}
    if kind=="pain":   # right hand clutching right ear
        C.relaxed_hands(arm,twist=30,curl=1.3,sides=("R",))
        C.reach_wrist(arm,"R",ear_R+Vector((-0.055,-0.03,-0.075)),Vector((-0.8,-0.2,-0.5)),1.0)
    elif kind=="hold": # right hand up, thumb+index pinch (earbud placed on the pinch point)
        C.relaxed_hands(arm,twist=20,curl=1.5,sides=("R",))
        C.reach_wrist(arm,"R",Vector((seat.x-0.16,seat.y-0.44,seat.z+0.46)),Vector((-0.6,-0.3,-0.7)),1.0)
        # pinch: thumb + index nearly straight, slight curl; others stay curled
        for f,angs in (("1",(6,10,8)),("2",(14,20,14))):
            for j,a in zip((1,2,3),angs):
                pb=P.get(f"finger{f}-{j}.R")
                if pb: pb.rotation_mode="XYZ"; pb.rotation_euler=(math.radians(a),0,0)
    elif kind=="throw":# right arm extended toward bin (his right, camera left)
        C.relaxed_hands(arm,twist=20,curl=0.25,sides=("R",))
        C.reach_wrist(arm,"R",Vector((seat.x-0.52,seat.y-0.38,seat.z+0.38)),Vector((-0.5,-0.2,-0.8)),1.0)
    elif kind=="recoil":
        C.relaxed_hands(arm,twist=30,curl=0.4,sides=("R",))
        C.reach_wrist(arm,"R",Vector((seat.x-0.30,seat.y-0.30,seat.z+0.55)),Vector((-0.7,-0.2,-0.6)),1.0)
    C.update()
    for s in ("L","R"): wrist[s]=wp(P["wrist."+s].tail)
    tips={f:wp(P[f"finger{f}-3.R"].tail) for f in "12345"}
    print("FINGERTIPS_R",{f:tuple(round(v,3) for v in t) for f,t in tips.items()},flush=True)
    C.face_set(body,expr)
    return dict(head=head_c,eyes=eyes,ear_R=ear_R,ear_L=ear_L,wrist=wrist,seat=seat,tips=tips)

def light(name,loc,energy,color=(1,0.9,0.8),size=0.4):
    ld=bpy.data.lights.new(name,'AREA'); ld.energy=energy; ld.color=color; ld.shape='DISK'; ld.size=size
    ob=bpy.data.objects.new(name,ld); ob.location=loc; C.link(ob)
    ob.rotation_euler=(Vector((0,0,0))-Vector(loc)).to_track_quat('-Z','Y').to_euler() if False else ob.rotation_euler
    return ob
def aim_light(ob,tgt):
    ob.rotation_euler=(Vector(tgt)-ob.location).to_track_quat('-Z','Y').to_euler()

IN_EAR_SCALE=0.85
def place_earbud_in_ear(root, ear_cen, head_c, side_sign):
    """Seat earbud IN the concha: bulb nestled in the ear bowl, silicone tip pointing
    into the canal (inward + slightly forward/down), stem hanging down along the jaw.
    side_sign: -1 right ear, +1 left ear. Earbud local: nozzle -X, stem -Z, bulb centre
    ~(0,0,0.012*scale)."""
    outward=Vector((ear_cen.x-head_c.x, ear_cen.y-head_c.y, 0))
    outward.normalize()
    forward=-side_sign*Vector((0,0,1)).cross(outward)   # face direction, yaw-aware
    nozzle_dir=(-outward + forward*0.16 + Vector((0,0,-0.06))).normalized()  # into canal
    stem_dir=(Vector((0,0,-1)) + forward*0.18 + outward*0.05).normalized()  # down along jaw
    x_axis=-nozzle_dir                                   # local +X = bulb back, outward
    z_axis=(-stem_dir - x_axis*(-stem_dir).dot(x_axis)).normalized()  # local +Z = up the stem
    y_axis=z_axis.cross(x_axis)
    mat=Matrix((x_axis,y_axis,z_axis)).transposed()      # columns = local axes in world
    bulb_center=ear_cen + outward*0.007 + forward*0.001 + Vector((0,0,0.005))
    root.rotation_euler=mat.to_euler()
    root.location=bulb_center - mat@Vector((0,0,0.012*IN_EAR_SCALE))
    return bulb_center

# ---------------------------------------------------------------- build all
def main():
    C.open_blend(os.path.join(ITCH,"build","02_set.blend"))
    sc=C.setup_scene()
    if TEST: sc.cycles.samples=8; sc.render.resolution_x=270; sc.render.resolution_y=480
    sc.view_settings.exposure=-0.90   # FIX warmer/deeper like itch round5 (was -0.55 pale)
    sc.render.use_motion_blur=False
    sc.cycles.samples=16; sc.cycles.use_adaptive_sampling=True; sc.cycles.adaptive_threshold=0.035; sc.cycles.max_bounces=6
    try:  # contact-shadow depth (fast GI AO)
        sc.cycles.use_fast_gi=True; sc.cycles.ao_factor=0.55; sc.cycles.ao_distance=0.6
    except Exception: pass
    if TEST: sc.cycles.samples=6; sc.cycles.adaptive_threshold=0.15
    mats()
    arm,body,L=setup_man()
    coll_ext=C.collection("EB_Exterior"); coll_ear=C.collection("EB_Ear")
    coll_cut=C.collection("EB_Cutaway"); coll_bat=C.collection("EB_Battery")
    # exterior props
    bin_ob=build_bin(coll_ext,(-0.84,1.58,0))
    case_ob=build_case(coll_ext,(-0.40,0.90,0.425)); case_ob.scale=(1.7,1.7,1.7)
    eb_ear=build_earbud("EB_inEar",coll_ext,scale=IN_EAR_SCALE)
    eb_ear2=build_earbud("EB_inEarL",coll_ext,scale=IN_EAR_SCALE)
    eb_hold=build_earbud("EB_held",coll_ext,scale=1.45,swollen=True,hot=0.4)
    eb_table=build_earbud("EB_table",coll_ext,scale=1.3,swollen=True,hot=0.8)
    eb_air=build_earbud("EB_air",coll_ext,scale=1.5)
    eb_case=build_earbud("EB_inCase",coll_ext,scale=1.6)
    smoke_table=smoke(coll_ext,(-0.10,0.98,0.50),n=6,scale=0.028,seed=21)
    flames_table=flames(coll_ext,(-0.10,0.98,0.455),n=7,spread=0.025,height=0.09,seed=22)
    # ear interior
    EAR_O=(40,0,0); ear=build_ear(coll_ear,EAR_O)
    eb_canal=build_earbud("EB_canal",coll_ear,scale=5.2)
    eb_canal.location=Vector(EAR_O)+Vector((-0.14,-0.02,0.05)); eb_canal.rotation_euler=(0,0,math.radians(180))
    # earbud local nozzle -X; rotate 180 about Z -> nozzle +X into canal, stem up... flip stem down via X rot
    # stem hangs DOWN (-Z local kept), nozzle +X into canal
    eb_canal_hot=build_earbud("EB_canalHot",coll_ear,scale=5.2,swollen=True,hot=1.0)
    eb_canal_hot.location=eb_canal.location; eb_canal_hot.rotation_euler=eb_canal.rotation_euler
    flames_canal=flames(coll_ear,Vector(EAR_O)+Vector((-0.03,-0.045,-0.03)),n=18,spread=0.085,height=0.21,seed=31)
    flames_drum=flames(coll_ear,Vector(EAR_O)+Vector((0.16,0,0.0)),n=16,spread=0.07,height=0.19,seed=32)
    smoke_canal=smoke(coll_ear,Vector(EAR_O)+Vector((-0.18,0,0.08)),n=7,scale=0.045,seed=33)
    # interior lights
    for nm,loc,e,col in (("EAR_Key",(39.55,-0.55,0.45),14,(1,0.88,0.75)),("EAR_Fill",(40.3,-0.6,-0.3),7,(1,0.8,0.7)),
                         ("EAR_Rim",(40.55,0.35,0.4),10,(1,0.75,0.6)),("EAR_Fire",(39.95,-0.25,0.05),5,(1,0.45,0.15))):
        aim_light(light(nm,loc,e,col,0.5),EAR_O)
    # cutaway set
    CUT_O=Vector((60,0,0))
    backdrop=blob("CUT_Backdrop",CUT_O+Vector((0,0.35,0)),(0.75,0.25,0.62),mat('EB_Backdrop',(0.30,0.16,0.20),0.85),coll_cut,seed=12,rough_amp=0.05)
    eb_cut=build_earbud("EB_cut",coll_cut,scale=7.5,cutaway=True)
    eb_cut.location=CUT_O+Vector((0.02,0,0.10)); eb_cut.rotation_euler=(0,0,math.radians(-14))
    aim_light(light("CUT_Key",(59.5,-0.7,0.55),10,(1,0.9,0.8),0.6),CUT_O)
    aim_light(light("CUT_Fill",(60.5,-0.65,-0.25),8,(0.9,0.95,1),0.6),CUT_O)
    # battery hero set
    BAT_O=Vector((80,0,0))
    backdrop2=blob("BAT_Backdrop",BAT_O+Vector((0,0.38,0)),(0.8,0.25,0.65),mat('EB_Backdrop2',(0.16,0.20,0.34),0.85),coll_bat,seed=13,rough_amp=0.05)
    bat_exploded=build_battery("BAT_exploded",coll_bat,scale=9.0,exploded=1.0,hot=0.35)
    bat_exploded.location=BAT_O+Vector((0,0,-0.20)); bat_exploded.rotation_euler=(math.radians(14),0,math.radians(-12))
    bat_swollen=build_battery("BAT_swollen",coll_bat,scale=9.0,swollen=True,hot=1.0)
    bat_swollen.location=BAT_O+Vector((0,0,-0.03)); bat_swollen.rotation_euler=(math.radians(16),0,math.radians(-20))
    sparks_bat=flames(coll_bat,BAT_O+Vector((0.03,0,0.085)),n=12,spread=0.045,height=0.24,seed=41)
    smoke_bat=smoke(coll_bat,BAT_O+Vector((0.03,0,0.24)),n=7,scale=0.05,seed=42)
    aim_light(light("BAT_Key",(79.5,-0.7,0.55),9,(1,0.9,0.8),0.6),BAT_O)
    aim_light(light("BAT_Fill",(80.5,-0.65,-0.2),8,(0.9,0.95,1),0.6),BAT_O)
    aim_light(light("BAT_Fire",(80.0,-0.3,0.15),10,(1,0.45,0.15),0.5),BAT_O)

    realism_upgrade(); gradient_world(COLOR['world']); color_fix()
    seat=L["hip_seat"]
    aim_light(light("EB_WarmKey",(-1.35,0.55,2.0),86,(1,0.82,0.62),0.9),Vector((seat.x,seat.y,1.0)))
    aim_light(light("EB_WarmFill",(0.75,0.45,1.5),30,(1,0.88,0.72),0.9),Vector((seat.x,seat.y,0.9)))
    aim_light(light("EB_Rim",(-0.15,3.15,2.15),55,(1,0.86,0.66),0.7),Vector((seat.x,seat.y,1.25)))
    aim_light(light("EB_TopSoft",(seat.x-0.2,seat.y-0.5,2.55),24,(1,0.93,0.84),1.1),Vector((seat.x,seat.y,0.9)))
    light_balance()
    cam=C.new_camera("CAM_EB",50,fstop=5.6)
    sc.camera=cam
    # shot table: n, name, line, kind(pose), expr, pitch, yaw, cam_off_from_target, target_kind, lens, show groups
    SHOTS=[
      (1,"hook_listening","S1","rest","relief",2,14,(-0.55,-2.15,0.35),"chest",44,['ear','case']),
      (2,"ear_close","S1","rest","neutral",2,10,(-0.52,-0.62,0.10),"earR",58,['ear']),
      (3,"earbud_macro_ear","S1","rest","neutral",0,14,(-0.30,-0.34,0.05),"earR",62,['ear']),
      (4,"canal_entry","S2","rest","neutral",4,0,(-0.20,-1.0,0.18),"earInt",52,['canal']),
      (5,"cutaway_battery","S2","rest","neutral",4,0,(0.10,-0.85,0.22),"cut",50,['cut']),
      (6,"battery_layers","S2","rest","neutral",4,0,(0.14,-1.08,0.26),"bat",50,['batExpl']),
      (7,"battery_swelling","S3","rest","neutral",4,0,(-0.16,-1.02,0.20),"bat",52,['batSwoll']),
      (8,"short_circuit_sparks","S3","rest","neutral",4,0,(0.06,-1.02,0.22),"bat",55,['batSwoll','batFire']),
      (9,"canal_heating","S3","rest","neutral",4,0,(-0.04,-1.0,0.18),"earInt",52,['canalHot','smokeCanal']),
      (10,"flames_in_canal","S4","rest","neutral",4,0,(-0.14,-1.0,0.16),"earInt",52,['canalHot','flamesCanal']),
      (11,"flames_at_eardrum","S4","rest","neutral",4,0,(0.22,-0.78,0.14),"drum",54,['flamesDrum']),
      (12,"ossicles_cochlea","S5","rest","neutral",4,0,(0.42,-0.85,0.18),"oss",50,['flamesDrum']),
      (13,"pain_hand_ear","S5","pain","frantic",10,18,(-0.62,-1.25,0.22),"eyes",52,['earHotExt']),
      (14,"rare_calm_case","S6","rest","relieved",8,6,(-0.22,-1.28,0.44),"table",50,['case','ear']),
      (15,"warning_swollen_held","S7","hold","itchy",14,10,(-0.26,-0.68,0.20),"held",55,['held']),
      (16,"warning_hot_smell","S7","recoil","itchy",12,12,(-0.30,-1.75,0.52),"table2",48,['tableHot']),
      (17,"throw_bin","S7","throw","annoyed",6,20,(-0.38,-2.85,0.58),"chestLow",42,['bin','air','ear']),
      (18,"final_relief","S8","rest","relieved",0,0,(-0.28,-1.85,0.32),"chest",46,['case']),
    ]
    groups={
      'ear':[eb_ear,eb_ear2],'earHotExt':[eb_ear], 'case':[case_ob,eb_case],'bin':[bin_ob],'air':[eb_air],
      'held':[eb_hold],'tableHot':[eb_table]+smoke_table+flames_table,
      'canal':[eb_canal],'canalHot':[eb_canal_hot],'flamesCanal':flames_canal,'flamesDrum':flames_drum,
      'smokeCanal':smoke_canal,'cut':[eb_cut],'batExpl':[bat_exploded],'batSwoll':[bat_swollen],
      'batFire':sparks_bat+smoke_bat,
    }
    all_dyn=[o for v in groups.values() for o in v]
    # ---------------- ANIMATION (estimated timings; Akash voice not yet received) ----
    # MEASURED Sabbir voice 34.273s: line boundaries silence-detect 3.72/6.93/13.17/17.16/23.63/25.99/31.85/33.92; 1029f voice +45 tail=1074
    SEG=[(1,1,50),(2,51,88),(3,89,126),(4,127,156),(5,157,186),(6,187,214),
         (7,215,278),(8,279,342),(9,343,402),(10,403,459),(11,460,516),(12,517,615),
         (13,616,714),(14,715,780),(15,781,841),(16,842,902),(17,903,962),(18,963,1074)]
    TOTAL=1074
    sc.frame_start=1; sc.frame_end=TOTAL
    sc.render.use_motion_blur=True; sc.render.motion_blur_shutter=0.35
    shotmap={s[0]:s for s in SHOTS}
    def key_obj(o,f):
        o.keyframe_insert("location",frame=f); o.keyframe_insert("rotation_euler",frame=f); o.keyframe_insert("scale",frame=f)
    def key_hide(o,f):
        for x in [o]+list(o.children_recursive):
            x.keyframe_insert("hide_render",frame=f); x.keyframe_insert("hide_viewport",frame=f)
    def key_pose(f):
        arm.keyframe_insert("location",frame=f)
        for pb in arm.pose.bones:
            pb.keyframe_insert("rotation_euler",frame=f)
            pb.keyframe_insert("location",frame=f)
        sk=body.data.shape_keys
        if sk:
            for kb in sk.key_blocks[1:]:
                kb.keyframe_insert("value",frame=f)
    rnd=random.Random(5)
    results=[]
    for (n,f0,f1) in SEG:
        (_,name,line,kind,expr,pitch,yaw,off,tkind,lens,show)=shotmap[n]
        # visibility for whole segment (constant)
        for o in all_dyn: hide(o,True)
        for gname in show:
            for o in groups[gname]: hide(o,False)
        if n==13: hide(eb_ear2,True)
        for o in all_dyn:
            key_hide(o,f0)
            if f1<TOTAL: key_hide(o,f1)
        # pose at start and end (subtle motion: pitch/yaw drift, expr same)
        for f,pd,yd in ((f0,0,0),(f1,3 if kind=="rest" else -2,4)):
            sc.frame_set(f)
            info=pose(arm,body,L,kind,expr,pitch+pd,yaw+yd)
            place_earbud_in_ear(eb_ear, info['ear_R'], info['head'], -1)
            place_earbud_in_ear(eb_ear2, info['ear_L'], info['head'], +1)
            pinch=(info['tips']['1']+info['tips']['2'])/2
            eb_hold.location=pinch+Vector((0.018,-0.020,-0.006)); eb_hold.rotation_euler=(math.radians(-10),0,math.radians(172))
            eb_table.location=Vector((-0.10,0.98,0.475)); eb_table.rotation_euler=(math.radians(78),0,math.radians(35))
            eb_case.location=Vector((-0.441,0.90,0.545)); eb_case.rotation_euler=(0,0,math.radians(180))
            if n!=17:
                eb_air.location=Vector((-0.80,1.47,0.55)); eb_air.rotation_euler=(0.6,0.4,2.2)
            key_pose(f)
            for o in (eb_ear,eb_ear2,eb_hold,eb_table,eb_case): key_obj(o,f)
            targets={'chest':info['head']+Vector((0,0,-0.30)),'eyes':info['eyes'],'earR':info['ear_R'],
                     'held':eb_hold.location+Vector((0.03,0,0.05)),'table':Vector((-0.36,0.98,0.80)),'table2':Vector((-0.22,1.05,0.62)),'chestLow':info['head']+Vector((-0.20,0,-0.50)),
                     'earInt':Vector(EAR_O)+Vector((-0.08,0,0.02)),'drum':Vector(EAR_O)+Vector((0.24,0,0.02)),
                     'oss':Vector(EAR_O)+Vector((0.45,0,0.03)),'cut':CUT_O+Vector((0,0,0.02)),'bat':BAT_O+Vector((0,0,0.03))}
            tgt=targets[tkind]
            k=0 if f==f0 else 1
            scale=1.14-0.24*k            # push-in
            ang=math.radians(-7+14*k)    # slow orbit
            o=Vector(off)*scale
            ox=o.x*math.cos(ang)-o.y*math.sin(ang); oy=o.x*math.sin(ang)+o.y*math.cos(ang)
            C.cam_key(cam,f,tgt+Vector((ox,oy,o.z)),tgt,lens=lens)
        # dynamics
        flame_groups=[g for g in show if g in ('flamesCanal','flamesDrum','batFire','tableHot')]
        for gname in flame_groups:
            for o in groups[gname]:
                base=o.scale.copy(); bloc=o.location.copy()
                for f in range(f0,f1+1,4):
                    t=(f-f0)/max(1,f1-f0)
                    grow=0.55+0.65*t
                    fl=rnd.uniform(0.82,1.22)
                    o.scale=(base.x*grow*fl,base.y*grow*fl,base.z*grow*rnd.uniform(0.85,1.35))
                    o.location=bloc+Vector((0,0,0.012*t))
                    key_obj(o,f)
                o.scale=base; o.location=bloc
        if n in (7,8):  # battery swelling pulse
            for f in range(f0,f1+1,6):
                t=(f-f0)/max(1,f1-f0); s=0.93+0.10*t+0.012*math.sin(t*20)
                bat_swollen.scale=(s,s,s); key_obj(bat_swollen,f)
            bat_swollen.scale=(1,1,1)
        if n==6:
            for f in (f0,f1):
                t=0 if f==f0 else 1
                bat_exploded.rotation_euler=(math.radians(14-6*t),0,math.radians(-12+16*t)); key_obj(bat_exploded,f)
        if n==5:
            for f in (f0,f1):
                t=0 if f==f0 else 1
                eb_cut.rotation_euler=(0,0,math.radians(-14+12*t)); key_obj(eb_cut,f)
        if n in (4,9,10):  # canal earbud pushes in / shakes when hot
            root=eb_canal if n==4 else eb_canal_hot
            base=root.location.copy()
            for f in range(f0,f1+1,5):
                t=(f-f0)/max(1,f1-f0)
                shake=0.004*math.sin(f*1.7) if n>4 else 0
                root.location=base+Vector((0.05*t,shake,shake)); key_obj(root,f)
            root.location=base
        if n==17:  # throw arc into open bin
            p0=Vector((-0.52,1.05,1.12)); p1=Vector((-0.86,1.30,1.25)); p2=Vector((-0.84,1.58,0.42))
            for f in range(f0,f1+1,3):
                t=(f-f0)/max(1,f1-f0); t=min(1,t*1.25)
                pos=(1-t)**2*p0+2*(1-t)*t*p1+t*t*p2
                eb_air.location=pos; eb_air.rotation_euler=(0.6+t*7,0.4+t*5,2.2+t*6)
                key_obj(eb_air,f)
        results.append(dict(n=n,name=name,line=line,f0=f0,f1=f1))
        print("SEG",n,name,f0,f1,flush=True)
    # camera markers per shot
    for (n,f0,f1) in SEG:
        mk=sc.timeline_markers.new(f"S{n:02d}",frame=f0); mk.camera=cam
    # save blend with everything visible
    for c in bpy.data.collections: c.hide_render=False
    C.save(os.path.join(HERE,"build","earbud_anim.blend"))
    merged={}
    jp=os.path.join(GATE,"shots_rendered.json")
    if os.path.exists(jp):
        try: merged={r["n"]:r for r in json.load(open(jp))}
        except Exception: merged={}
    for r in results: merged[r["n"]]=r
    json.dump([merged[k] for k in sorted(merged)],open(jp,"w"),indent=1)
    print("ANIM DONE",len(results))

C.stage("earbud animation build",main)
