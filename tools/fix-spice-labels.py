import sys, numpy as np
from PIL import Image
from scipy import ndimage as ndi

SRC='/home/my_workspace/website-customizer/2.jpg'
DPI=int(sys.argv[1]) if len(sys.argv)>1 else 300
OVAL_MM=35.0
STROKE_PX=4          # контур, пикселей готового изображения
SS=4                 # суперсэмплинг для гладких краёв

im=Image.open(SRC).convert('L')
g=np.array(im).astype(np.float32)
H,W=g.shape

# --- 1. находим овалы
w=g>128
w[:8]=0; w[-8:]=0; w[:,:8]=0; w[:,-8:]=0
filled=ndi.binary_opening(ndi.binary_fill_holes(w),iterations=2)
lab,n=ndi.label(filled)
ovals=[]
for i,s in enumerate(ndi.find_objects(lab)):
    bw=s[1].stop-s[1].start; bh=s[0].stop-s[0].start
    if bw>60 and bh>30: ovals.append((s[1].start,s[0].start,bw,bh,i+1))
assert len(ovals)==45, len(ovals)

# --- 2. масштаб: ширина овала -> 35 мм
src_w=84.3
target_w=OVAL_MM/25.4*DPI
k=target_w/src_w
print('овал в исходнике',src_w,'px; масштаб',round(k,3),'; цель',round(target_w,1),'px')

# --- 3. полотно: панель исходника (8..496 x 8..477)
PX0,PY0,PX1,PY1=8,8,496,477
CW=int(round((PX1-PX0)*k)); CH=int(round((PY1-PY0)*k))
canvas=np.full((CH,CW),255,np.uint8)

def render_oval(x,y,bw,bh,lid):
    m=4
    x0,y0=x-m,y-m; x1,y1=x+bw+m,y+bh+m
    gc=g[y0:y1,x0:x1]
    mask=(lab[y0:y1,x0:x1]==lid)
    inner=ndi.binary_erosion(mask,iterations=3)
    outer=ndi.binary_dilation(mask,iterations=2)
    # поле для суб-пиксельной границы: внутри 255, снаружи 0, на кромке — реальная яркость
    F=np.where(inner,255.0,np.where(outer,gc,0.0)).astype(np.float32)
    # размер плитки на выходе (целые пиксели, ширина плитки кратна масштабу)
    tw=int(round((x1-x0)*k)); th=int(round((y1-y0)*k))
    big=(tw*SS,th*SS)
    Fi=Image.fromarray(F).resize(big,Image.LANCZOS)
    Gi=Image.fromarray(gc).resize(big,Image.LANCZOS)
    Fa=np.array(Fi); Ga=np.array(Gi)
    Fa=ndi.gaussian_filter(Fa,sigma=0.9*k*SS)   # сглаживаем ступеньки/шум JPEG на кромке
    m_ss=Fa>128                         # форма овала
    # резкий текст: сигмоида вокруг порога (чуть выше 128, чтобы тонкие штрихи не рвались)
    sig=lambda v:1/(1+np.exp((v-150)/(3.0)))
    lo,hi=sig(255.0),sig(0.0)
    ink=np.clip((sig(Ga)-lo)/(hi-lo),0,1)   # 1 = чёрный
    ink[ink<0.06]=0                          # шум JPEG: белый фон строго 255
    # контур 2 px внутрь от края
    dist=ndi.distance_transform_edt(m_ss)
    ring=dist<=STROKE_PX*SS
    out=np.full(Fa.shape,255.0,np.float32)
    inside=m_ss
    out[inside]=255*(1-ink[inside])
    out[inside&ring]=0
    # сворачиваем суперсэмплинг
    o=Image.fromarray(out.astype(np.uint8)).resize((tw,th),Image.BOX)
    return np.array(o),(x0-PX0)*k,(y0-PY0)*k

widths=[]
for (x,y,bw,bh,lid) in ovals:
    tile,ox,oy=render_oval(x,y,bw,bh,lid)
    ox=int(round(ox)); oy=int(round(oy))
    th,tw=tile.shape
    # вставляем «минимумом»: белые поля плитки не затирают соседей
    region=canvas[oy:oy+th,ox:ox+tw]
    canvas[oy:oy+th,ox:ox+tw]=np.minimum(region,tile[:region.shape[0],:region.shape[1]])
    row=tile[th//2]
    dark=np.where(row<128)[0]
    widths.append(dark.max()-dark.min()+1)

print('ширина овалов на выходе (px): мин',min(widths),'макс',max(widths),'; цель',round(target_w,1))
out=Image.fromarray(canvas)
out.save('/home/my_workspace/website-customizer/2-fixed.png',dpi=(DPI,DPI))
out.convert('RGB').save('/home/my_workspace/website-customizer/2-fixed.jpg',quality=95,dpi=(DPI,DPI),subsampling=0)
print('готово',out.size,'=',round(out.size[0]/DPI*25.4,1),'x',round(out.size[1]/DPI*25.4,1),'мм')
