from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
import math, random

BASE = Path(__file__).resolve().parent.parent
src = Image.open(BASE / 'assets/art/ui/brand/emblem.png').convert('RGBA')
out = BASE / 'assets/art/ui/brand'
random.seed(1206)

def radial_bg(size):
    im = Image.new('RGBA', (size, size), (8, 11, 17, 255))
    px = im.load()
    c = (size-1)/2
    for y in range(size):
        for x in range(size):
            dx=(x-c)/c; dy=(y-c)/c; r=math.sqrt(dx*dx+dy*dy)
            t=max(0.0, 1.0-r)
            col=(int(8+13*t), int(11+22*t), int(17+27*t), 255)
            px[x,y]=col
    dr=ImageDraw.Draw(im)
    for i in range(80):
        x=random.randint(8,size-8); y=random.randint(8,size-8)
        a=random.randint(35,120)
        r=random.choice([1,1,1,2])
        dr.ellipse((x-r,y-r,x+r,y+r), fill=(230,205,140,a))
    return im

# Legacy icon 192 (dark rounded-ish square background + emblem)
legacy = radial_bg(192)
em = src.resize((176,176), Image.Resampling.LANCZOS)
legacy.alpha_composite(em, ((192-176)//2, (192-176)//2))
legacy.convert('RGB').save(out / 'android_legacy_192.png')

# Adaptive foreground 432: emblem within safe zone (260 px), transparent
fg = Image.new('RGBA', (432,432), (0,0,0,0))
em2 = src.resize((264,264), Image.Resampling.LANCZOS)
fg.alpha_composite(em2, ((432-264)//2, (432-264)//2))
fg.save(out / 'android_adaptive_foreground_432.png')

# Adaptive background 432: ink night + faint gold ring / stars
bg = radial_bg(432)
dr = ImageDraw.Draw(bg)
dr.ellipse((46,46,386,386), outline=(154,122,63,65), width=3)
dr.ellipse((62,62,370,370), outline=(90,68,36,45), width=1)
bg.convert('RGB').save(out / 'android_adaptive_background_432.png')
print('android icons written')
