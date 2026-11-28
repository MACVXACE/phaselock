def L(h):
    h=h.lstrip('#'); c=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    c=[x/12.92 if x<=0.04045 else ((x+0.055)/1.055)**2.4 for x in c]
    return 0.2126*c[0]+0.7152*c[1]+0.0722*c[2]
def cr(a,b):
    la,lb=sorted([L(a),L(b)],reverse=True); return (la+0.05)/(lb+0.05)
bgs={"bg":"#0B0E12","surface":"#12161B","surface-raised":"#1A2028"}
fg={"text":"#DDE3E9","text-muted":"#8B96A1","text-faint(min 3:1 non-text)":"#5E6873",
    "trace-ours":"#6FC3D4","trace-ref":"#B4BDC6","trace-raw":"#6B7682","trace-forecast":"#6FC3D4",
    "warn":"#E0A33A","fault":"#F07178","ok":"#7FC99A","grid-major":"#2A323C","border":"#2A323C"}
for k,v in fg.items():
    print(f"{k:32s}{v}  "+"  ".join(f"{bn}={cr(v,bv):5.2f}" for bn,bv in bgs.items()))
