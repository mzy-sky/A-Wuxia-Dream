from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent.parent
SHOTS = BASE / 'screenshots'
OUT = SHOTS / '00_overview.png'

items = [
    ('01_title.png', '标题 · 血月孤剑'),
    ('03_hero_select.png', '命格三选 · 择一道入江湖'),
    ('04_hub.png', '落雁镇 · 夜'),
    ('05_bounty_board.png', '论剑台 · 六道悬赏'),
    ('06_battle.png', '像素卡牌论剑'),
    ('11_alchemy.png', '百草丹房 · 十三丹方'),
    ('12_cultivation.png', '周天闭关 · 九穴周天'),
    ('13_compendium_cards.png', '江湖录 · 武学卡牌'),
    ('18_lan_room.png', '同袍论剑 · 局域网房间'),
    ('19_lan_battle.png', '同袍论剑 · 双人对战'),
    ('20_online_closed.png', '网络联机大厅 · 未开放占位'),
    ('21_ending.png', '终幕 · 一梦江湖'),
]

COL = 3
CW, CH = 600, 338
GAP = 16
MARGIN = 28
TOP = 96
CAP_H = 34
ROW_H = CH + CAP_H + 8
ROWS = (len(items) + COL - 1) // COL
W = MARGIN * 2 + CW * COL + GAP * (COL - 1)
H = TOP + ROWS * ROW_H + GAP * (ROWS - 1) + 54

canvas = Image.new('RGB', (W, H), (8, 11, 17))
dr = ImageDraw.Draw(canvas)
try:
    f_main = ImageFont.truetype(str(BASE / 'assets/fonts/MaShanZheng.ttf'), 56)
    f_sub = ImageFont.truetype(str(BASE / 'assets/fonts/FusionPixel12.ttf'), 21)
    f_cap = ImageFont.truetype(str(BASE / 'assets/fonts/FusionPixel12.ttf'), 22)
except Exception as e:
    print('font err', e)
    f_main = f_sub = f_cap = ImageFont.load_default()

dr.text((MARGIN, 18), '一个武侠梦', font=f_main, fill=(236, 208, 138))
tw = dr.textlength('一个武侠梦', font=f_main)
dr.text((MARGIN + tw + 24, 44), '画面总览  ·  WUXIA DREAM  —  PIXEL CARD SAGA  ·  SCREENSHOT OVERVIEW', font=f_sub, fill=(184, 194, 182))
dr.line((MARGIN, 88, W - MARGIN, 88), fill=(154, 122, 63), width=2)

for i, (fn, cap) in enumerate(items):
    r, c = divmod(i, COL)
    x = MARGIN + c * (CW + GAP)
    y = TOP + r * (ROW_H + GAP)
    im = Image.open(SHOTS / fn).convert('RGB').resize((CW, CH), Image.Resampling.LANCZOS)
    canvas.paste(im, (x, y))
    dr.rectangle((x - 1, y - 1, x + CW, y + CH), outline=(96, 76, 40), width=2)
    tw = dr.textlength(cap, font=f_cap)
    dr.text((x + (CW - tw) // 2, y + CH + 9), cap, font=f_cap, fill=(217, 210, 189))

dr.line((MARGIN, H - 40, W - MARGIN, H - 40), fill=(72, 62, 45), width=1)
dr.text((MARGIN, H - 33), '一个武侠梦 v1.0  ·  1280×720 原创像素画面  ·  Godot 4.8 / GDScript  ·  24 张验收截图见 screenshots/', font=f_sub, fill=(154, 154, 138))
canvas.save(OUT)
print('saved', OUT, canvas.size)