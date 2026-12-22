from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent.parent
SHOTS = BASE / 'screenshots'
OUT = SHOTS / '00_overview_v11.png'

items = [
    ('04_hub.png', '落雁镇 · 江湖万象'),
    ('12_cultivation.png', '周天闭关 · 机缘进度'),
    ('24_forge.png', '百炼工坊 · 装备打造'),
    ('26_shop.png', '江湖商肆 · 五类货品'),
    ('28_secret_select.png', '秘境试炼 · 周四开放'),
    ('29_secret_theater.png', '秘境剧场 · 横版推进'),
    ('30_event_dialogue.png', '江湖奇遇 · 剧情对话'),
    ('31_event_choice.png', '奇遇抉择 · 事件等级'),
    ('32_dice.png', '掷骰定先手 · 周目加成'),
    ('33_event_battle.png', '奇遇战书 · 事件对战'),
    ('34_helper_battle.png', '援手助战 · 白衣剑客'),
    ('36_helper_reward.png', '援手回礼 · 额外奖励'),
]
COL, CW, CH, GAP, MARGIN, TOP, CAP_H = 3, 600, 338, 16, 28, 96, 34
ROW_H = CH + CAP_H + 8
ROWS = (len(items) + COL - 1) // COL
W = MARGIN * 2 + CW * COL + GAP * (COL - 1)
H = TOP + ROWS * ROW_H + GAP * (ROWS - 1) + 54
canvas = Image.new('RGB', (W, H), (8, 11, 17))
dr = ImageDraw.Draw(canvas)
f_main = ImageFont.truetype(str(BASE / 'assets/fonts/MaShanZheng.ttf'), 56)
f_sub = ImageFont.truetype(str(BASE / 'assets/fonts/FusionPixel12.ttf'), 21)
f_cap = ImageFont.truetype(str(BASE / 'assets/fonts/FusionPixel12.ttf'), 22)
dr.text((MARGIN, 18), '一个武侠梦', font=f_main, fill=(236, 208, 138))
tw = dr.textlength('一个武侠梦', font=f_main)
dr.text((MARGIN + tw + 24, 44), 'v1.1 江湖万象  ·  WUXIA DREAM  —  EXPANSION OVERVIEW', font=f_sub, fill=(184, 194, 182))
dr.line((MARGIN, 88, W - MARGIN, 88), fill=(154, 122, 63), width=2)
for i, (fn, cap) in enumerate(items):
    r, c = divmod(i, COL)
    x = MARGIN + c * (CW + GAP); y = TOP + r * (ROW_H + GAP)
    im = Image.open(SHOTS / fn).convert('RGB').resize((CW, CH), Image.Resampling.LANCZOS)
    canvas.paste(im, (x, y))
    dr.rectangle((x - 1, y - 1, x + CW, y + CH), outline=(96, 76, 40), width=2)
    tw = dr.textlength(cap, font=f_cap)
    dr.text((x + (CW - tw) // 2, y + CH + 9), cap, font=f_cap, fill=(217, 210, 189))
dr.line((MARGIN, H - 40, W - MARGIN, H - 40), fill=(72, 62, 45), width=1)
dr.text((MARGIN, H - 33), '一个武侠梦 v1.1.0  ·  修炼等级·百炼工坊·江湖商肆·秘境试炼·随机事件·周目掷骰  ·  Godot 4.8 / GDScript', font=f_sub, fill=(154, 154, 138))
canvas.save(OUT)
print('saved', OUT, canvas.size)
