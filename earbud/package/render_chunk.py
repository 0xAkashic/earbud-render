import os,sys,time
import bpy
a=sys.argv[sys.argv.index("--")+1:]
f0,f1=(int(v) for v in a[0].split("-"))
sc=bpy.context.scene
assert sc.render.engine=="CYCLES", sc.render.engine
print("RENDER",f0,f1,sc.render.resolution_x,sc.render.resolution_y,sc.cycles.samples,flush=True)
out=os.path.join(os.path.dirname(os.path.abspath(__file__)),"frames"); os.makedirs(out,exist_ok=True)
for f in range(f0,f1+1):
    p=os.path.join(out,f"k_{f:04d}.png")
    if os.path.exists(p): continue
    t=time.time(); sc.frame_set(f); sc.render.filepath=p
    bpy.ops.render.render(write_still=True)
    print(f"FRAME {f}/{f1} {time.time()-t:.1f}s",flush=True)
print("RENDER DONE",f0,f1,flush=True)
