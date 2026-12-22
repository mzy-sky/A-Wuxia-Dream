extends RefCounted
class_name GameData

## 《一个武侠梦》内容数据库：英雄、卡牌、强敌、药材、丹方、经脉、境界。
## 本文件只存数据与纯查询函数，不依赖场景树或存档。

const HEROES: Dictionary = {
    "mo": {
        "id": "mo", "name": "墨无涯", "title": "孤鸿剑客", "path": "剑心", "difficulty": "易",
        "hp": 70, "qi": 3,
        "portrait": "res://assets/art/heroes/mo_portrait.png",
        "face": "res://assets/art/heroes/mo_face.png",
        "accent": "#e05a48",
        "passive": "mo_sword", "passive_name": "剑心通明",
        "passive_desc": "每回合打出的第一张【剑招】牌伤害 +3。",
        "quote": "一剑霜寒十四州，孤鸿照影不回头。",
        "bio": "曾为名门首徒，一夜间师门尽毁。他背一柄旧剑走入江湖，只为查明那一夜真正的执刀人。剑快，话少，酒量却出奇地好。",
        "tags": ["连招", "爆发", "易上手"],
        "start_deck": ["n01", "n01", "n01", "m01", "m01", "n03", "n04", "m03", "m02", "n02"]
    },
    "su": {
        "id": "su", "name": "苏青鸾", "title": "青囊丹师", "path": "丹心", "difficulty": "中",
        "hp": 62, "qi": 3,
        "portrait": "res://assets/art/heroes/su_portrait.png",
        "face": "res://assets/art/heroes/su_face.png",
        "accent": "#6fc7a4",
        "passive": "su_pill", "passive_name": "丹心妙手",
        "passive_desc": "每回合首次服用丹药时，额外回复 2 点气血。",
        "quote": "药有三分毒，人心却有七分暖。",
        "bio": "药王谷最后一位传人。她带着一只旧药囊与半卷《青囊残篇》下山，誓要寻齐十三味失传丹方，也顺便看看这乱世还有没有救。",
        "tags": ["中毒", "回复", "丹药联动"],
        "start_deck": ["s01", "s01", "s02", "s02", "s03", "s04", "s04", "s05", "n04", "n03"]
    },
    "qing": {
        "id": "qing", "name": "清尘子", "title": "玄门道士", "path": "道心", "difficulty": "难",
        "hp": 66, "qi": 3,
        "portrait": "res://assets/art/heroes/qing_portrait.png",
        "face": "res://assets/art/heroes/qing_face.png",
        "accent": "#a999ef",
        "passive": "qing_block", "passive_name": "道法自然",
        "passive_desc": "每回合首次获得护盾时，额外获得 2 点护盾。",
        "quote": "无量天尊。贫道这一符，可不长眼。",
        "bio": "云游四方的散修，自称在梦里见过三清。他画符从不守规矩，雷法却准得出奇，总说这一切不过是天道顺手推舟。",
        "tags": ["护盾", "符雷", "控制"],
        "start_deck": ["q01", "q01", "q01", "q02", "q02", "q03", "q04", "q05", "q07", "n04"]
    }
}
const HERO_ORDER: Array = ["mo", "su", "qing"]

const ENEMY_ORDER: Array = ["e1", "e2", "e3", "e4", "e5", "e6"]
const ENEMIES: Dictionary = {
    "e1": {
        "id": "e1", "name": "刀疤三", "title": "竹林劫匪", "order": 1, "difficulty": 1,
        "hp": 44,
        "portrait": "res://assets/art/enemies/e1_portrait.png",
        "face": "res://assets/art/enemies/e1_face.png",
        "background": "res://assets/art/backgrounds/battle_bamboo.png",
        "quote": "此山是我开，要从此路过，留下买命财！",
        "desc": "盘踞落雁镇外竹林的亡命刀客，面上一道刀疤，专劫过路商旅。手中大刀看着唬人，刀法却破绽不少。",
        "rewards": {"xp_first": 40, "xp_repeat": 10, "ingredients": {"chilingzhi": 1, "xuejiecao": 1, "leijimu": 1, "zhusha": 1}, "first_extra": {"leijimu": 1, "zhusha": 1}},
        "intents": {
            "slash": {"id": "slash", "name": "劈风刀", "icon": "sword", "desc": "造成 7 点伤害。", "effects": [{"type": "attack", "value": 7}]},
            "double": {"id": "double", "name": "乱披风", "icon": "sword", "desc": "造成 3 点伤害 2 次。", "effects": [{"type": "attack", "value": 3}, {"type": "attack", "value": 3}]},
            "guard": {"id": "guard", "name": "横刀立马", "icon": "block", "desc": "获得 6 点护盾，获得 1 点力量。", "effects": [{"type": "block", "value": 6}, {"type": "status", "target": "self", "status": "strength", "value": 1}]}
        },
        "pattern": ["slash", "double", "guard"], "specials": []
    },
    "e2": {
        "id": "e2", "name": "阿紫", "title": "五毒门弟子", "order": 2, "difficulty": 2,
        "hp": 52,
        "portrait": "res://assets/art/enemies/e2_portrait.png",
        "face": "res://assets/art/enemies/e2_face.png",
        "background": "res://assets/art/backgrounds/battle_bamboo.png",
        "quote": "嘻嘻，中了我的蛊，可要疼上三天三夜呢。",
        "desc": "五毒门最年轻的弟子，笑眯眯的面孔下藏着满身毒虫与蛊术。她最恨别人叫她小丫头。",
        "rewards": {"xp_first": 48, "xp_repeat": 12, "ingredients": {"shedacao": 1, "xuejiecao": 1, "hantanlian": 1, "zhusha": 1}, "first_extra": {"wugenshui": 1}},
        "intents": {
            "poison_hand": {"id": "poison_hand", "name": "毒砂掌", "icon": "poison", "desc": "造成 5 点伤害，施加 3 层中毒。", "effects": [{"type": "attack", "value": 5}, {"type": "status", "target": "opponent", "status": "poison", "value": 3}]},
            "snake": {"id": "snake", "name": "双蛇吐信", "icon": "poison", "desc": "造成 3 点伤害 2 次，施加 2 层中毒。", "effects": [{"type": "attack", "value": 3}, {"type": "attack", "value": 3}, {"type": "status", "target": "opponent", "status": "poison", "value": 2}]},
            "mist": {"id": "mist", "name": "五毒瘴", "icon": "block", "desc": "获得 6 点护盾，施加 2 层虚弱。", "effects": [{"type": "block", "value": 6}, {"type": "status", "target": "opponent", "status": "weak", "value": 2}]},
            "noxious": {"id": "noxious", "name": "噬心蛊", "icon": "poison", "desc": "施加 5 层中毒和 1 层虚弱。", "effects": [{"type": "status", "target": "opponent", "status": "poison", "value": 5}, {"type": "status", "target": "opponent", "status": "weak", "value": 1}]}
        },
        "pattern": ["poison_hand", "snake", "mist", "noxious"], "specials": []
    },
    "e3": {
        "id": "e3", "name": "铁山", "title": "铁掌帮护法", "order": 3, "difficulty": 3,
        "hp": 62,
        "portrait": "res://assets/art/enemies/e3_portrait.png",
        "face": "res://assets/art/enemies/e3_face.png",
        "background": "res://assets/art/backgrounds/battle_temple.png",
        "quote": "我这双铁掌，专开硬骨头。",
        "desc": "铁掌帮左护法，一双铁掌能开碑裂石，坚信力气才是江湖唯一的道理。护盾厚重，需防他蓄力后的碎岩一掌。",
        "rewards": {"xp_first": 58, "xp_repeat": 14, "ingredients": {"xuantiesha": 1, "leijimu": 1, "chilingzhi": 1, "zhusha": 1}, "first_extra": {"dimai": 1}},
        "intents": {
            "palm": {"id": "palm", "name": "铁掌开碑", "icon": "sword", "desc": "造成 11 点伤害。", "effects": [{"type": "attack", "value": 11}]},
            "shirt": {"id": "shirt", "name": "铁布衫", "icon": "block", "desc": "获得 10 点护盾，获得 1 点力量。", "effects": [{"type": "block", "value": 10}, {"type": "status", "target": "self", "status": "strength", "value": 1}]},
            "shoulder": {"id": "shoulder", "name": "震山靠", "icon": "vulnerable", "desc": "造成 7 点伤害，施加 1 层易伤。", "effects": [{"type": "attack", "value": 7}, {"type": "status", "target": "opponent", "status": "vulnerable", "value": 1}]},
            "breath": {"id": "breath", "name": "罡气护体", "icon": "regen", "desc": "获得 6 点护盾，获得 2 层回春。", "effects": [{"type": "block", "value": 6}, {"type": "status", "target": "self", "status": "regen", "value": 2}]},
            "pierce": {"id": "pierce", "name": "碎岩掌", "icon": "sword", "desc": "无视护盾，造成 9 点伤害。", "effects": [{"type": "attack", "value": 9, "ignore_block": true}]}
        },
        "pattern": ["palm", "shirt", "shoulder", "breath"],
        "specials": [{"intent": "pierce", "when": "player_block"}]
    },
    "e4": {
        "id": "e4", "name": "玄清", "title": "青城叛徒", "order": 4, "difficulty": 3,
        "hp": 72,
        "portrait": "res://assets/art/enemies/e4_portrait.png",
        "face": "res://assets/art/enemies/e4_face.png",
        "background": "res://assets/art/backgrounds/battle_temple.png",
        "quote": "青城负我，我便负尽天下人。",
        "desc": "昔日青城派的大师兄，因偷学禁术被逐出师门，从此以雷法为祸一方。他的定身符与天雷破，最是阴狠。",
        "rewards": {"xp_first": 68, "xp_repeat": 16, "ingredients": {"wugenshui": 1, "leijimu": 1, "hantanlian": 1, "zhusha": 1}, "first_extra": {"yuehualu": 1}},
        "intents": {
            "thunder": {"id": "thunder", "name": "引雷符", "icon": "sword", "desc": "造成 8 点伤害。", "effects": [{"type": "attack", "value": 8}]},
            "sword": {"id": "sword", "name": "青城剑诀", "icon": "sword", "desc": "造成 4 点伤害 2 次。", "effects": [{"type": "attack", "value": 4}, {"type": "attack", "value": 4}]},
            "seal": {"id": "seal", "name": "定身符", "icon": "stun", "desc": "使对手定身 1 回合。", "effects": [{"type": "status", "target": "opponent", "status": "stun", "value": 1}]},
            "reverse": {"id": "reverse", "name": "五行逆行", "icon": "strength", "desc": "获得 8 点护盾，获得 2 点力量。", "effects": [{"type": "block", "value": 8}, {"type": "status", "target": "self", "status": "strength", "value": 2}]},
            "heaven": {"id": "heaven", "name": "天雷破", "icon": "sword", "desc": "造成 12 点伤害，施加 1 层易伤。", "effects": [{"type": "attack", "value": 12}, {"type": "status", "target": "opponent", "status": "vulnerable", "value": 1}]}
        },
        "pattern": ["thunder", "sword", "seal", "reverse"],
        "specials": [{"intent": "heaven", "when": "low_hp"}, {"intent": "heaven", "when": "turn_3"}]
    },
    "e5": {
        "id": "e5", "name": "夜枭", "title": "血衣楼刺客", "order": 5, "difficulty": 4,
        "hp": 80,
        "portrait": "res://assets/art/enemies/e5_portrait.png",
        "face": "res://assets/art/enemies/e5_face.png",
        "background": "res://assets/art/backgrounds/battle_temple.png",
        "quote": "月黑风高，正适合收命。",
        "desc": "血衣楼的头号刺客，来去如夜枭，只要价钱合适，连影子都能杀。擅长易伤连击，濒死时会以血祭强化自身。",
        "rewards": {"xp_first": 78, "xp_repeat": 18, "ingredients": {"xuejiecao": 1, "shedacao": 1, "wugenshui": 1, "xuantiesha": 1}, "first_extra": {"jiaogu": 1}},
        "intents": {
            "stab": {"id": "stab", "name": "血影刺", "icon": "sword", "desc": "造成 4 点伤害 2 次，施加 1 层易伤。", "effects": [{"type": "attack", "value": 4}, {"type": "attack", "value": 4}, {"type": "status", "target": "opponent", "status": "vulnerable", "value": 1}]},
            "throat": {"id": "throat", "name": "割喉", "icon": "weak", "desc": "造成 11 点伤害，施加 2 层虚弱。", "effects": [{"type": "attack", "value": 11}, {"type": "status", "target": "opponent", "status": "weak", "value": 2}]},
            "hide": {"id": "hide", "name": "隐于夜", "icon": "block", "desc": "获得 10 点护盾，获得 1 点力量。", "effects": [{"type": "block", "value": 10}, {"type": "status", "target": "self", "status": "strength", "value": 1}]},
            "dance": {"id": "dance", "name": "血刃连舞", "icon": "sword", "desc": "造成 4 点伤害 3 次。", "effects": [{"type": "attack", "value": 4}, {"type": "attack", "value": 4}, {"type": "attack", "value": 4}]},
            "blood_sacrifice": {"id": "blood_sacrifice", "name": "血祭", "icon": "strength", "desc": "失去 4 点气血，获得 3 点力量。", "effects": [{"type": "lose_hp", "value": 4}, {"type": "status", "target": "self", "status": "strength", "value": 3}]}
        },
        "pattern": ["stab", "throat", "hide", "dance"],
        "specials": [{"intent": "blood_sacrifice", "when": "low_hp"}]
    },
    "e6": {
        "id": "e6", "name": "焰罗刹", "title": "魔教护法", "order": 6, "difficulty": 5,
        "hp": 108,
        "portrait": "res://assets/art/enemies/e6_portrait.png",
        "face": "res://assets/art/enemies/e6_face.png",
        "background": "res://assets/art/backgrounds/battle_cliff.png",
        "quote": "区区凡人，也敢窥探长生？",
        "desc": "魔教左护法，业火焚身而不灭。她守在血月崖上，等候传说中能渡劫之人。血月之下，她的业火会焚尽一切。",
        "rewards": {"xp_first": 100, "xp_repeat": 25, "ingredients": {"fenghuangjin": 1, "jiaogu": 1, "yuehualu": 1, "dimai": 1}, "first_extra": {"fenghuangjin": 1}},
        "intents": {
            "claw": {"id": "claw", "name": "业火掌", "icon": "sword", "desc": "造成 9 点伤害，施加 1 层易伤。", "effects": [{"type": "attack", "value": 9}, {"type": "status", "target": "opponent", "status": "vulnerable", "value": 1}]},
            "wave": {"id": "wave", "name": "血海翻涌", "icon": "weak", "desc": "造成 4 点伤害 3 次，施加 1 层虚弱。", "effects": [{"type": "attack", "value": 4}, {"type": "attack", "value": 4}, {"type": "attack", "value": 4}, {"type": "status", "target": "opponent", "status": "weak", "value": 1}]},
            "guard": {"id": "guard", "name": "魔焰护体", "icon": "block", "desc": "获得 12 点护盾，获得 2 点力量。", "effects": [{"type": "block", "value": 12}, {"type": "status", "target": "self", "status": "strength", "value": 2}]},
            "soul": {"id": "soul", "name": "摄魂", "icon": "weak", "desc": "施加 2 层虚弱和 2 层易伤。", "effects": [{"type": "status", "target": "opponent", "status": "weak", "value": 2}, {"type": "status", "target": "opponent", "status": "vulnerable", "value": 2}]},
            "hell": {"id": "hell", "name": "罗刹焚天", "icon": "sword", "desc": "造成 14 点伤害。", "effects": [{"type": "attack", "value": 14}]}
        },
        "pattern": ["claw", "wave", "guard", "soul"],
        "specials": [{"intent": "hell", "when": "low_hp"}, {"intent": "hell", "when": "turn_3"}]
    }
}

const CARDS: Dictionary = {
    # ---- 中立 · 6 ----
    "n01": {"id": "n01", "name": "基础剑法", "type": "剑招", "rarity": 0, "cost": 1, "target": "enemy", "hero": "neutral", "desc": "造成 6 点伤害。", "flavor": "剑起于微末，意在江湖。", "art": "res://assets/art/cards/n01.png", "effects": [{"type": "attack", "value": 6}]},
    "n02": {"id": "n02", "name": "吐纳", "type": "内功", "rarity": 0, "cost": 1, "target": "self", "hero": "neutral", "desc": "获得 1 点内力，抽 1 张牌。", "flavor": "一呼一吸，自有天地。", "art": "res://assets/art/cards/n02.png", "effects": [{"type": "gain_qi", "value": 1}, {"type": "draw", "value": 1}]},
    "n03": {"id": "n03", "name": "铁布衫", "type": "内功", "rarity": 0, "cost": 1, "target": "self", "hero": "neutral", "desc": "获得 7 点护盾。", "flavor": "筋骨如铁，心似止水。", "art": "res://assets/art/cards/n03.png", "effects": [{"type": "block", "value": 7}]},
    "n04": {"id": "n04", "name": "流云步", "type": "身法", "rarity": 1, "cost": 1, "target": "self", "hero": "neutral", "desc": "获得 5 点护盾，抽 1 张牌。", "flavor": "身随云去，影落无声。", "art": "res://assets/art/cards/n04.png", "effects": [{"type": "block", "value": 5}, {"type": "draw", "value": 1}]},
    "n05": {"id": "n05", "name": "心眼", "type": "内功", "rarity": 1, "cost": 1, "target": "self", "hero": "neutral", "desc": "抽 2 张牌。若本回合已打出 2 张牌，再抽 1 张。", "flavor": "闭目观心，万法自明。", "art": "res://assets/art/cards/n05.png", "effects": [{"type": "draw", "value": 2}, {"type": "draw", "value": 1, "cond": {"type": "played_at_least", "value": 2}}]},
    "n06": {"id": "n06", "name": "飞蝗石", "type": "身法", "rarity": 0, "cost": 0, "target": "enemy", "hero": "neutral", "desc": "造成 3 点伤害。", "flavor": "路边顽石，亦可取人性命。", "art": "res://assets/art/cards/n06.png", "effects": [{"type": "attack", "value": 3}]},
    # ---- 墨无涯 · 10 ----
    "m01": {"id": "m01", "name": "破风斩", "type": "剑招", "rarity": 0, "cost": 1, "target": "enemy", "hero": "mo", "desc": "造成 9 点伤害。", "flavor": "剑未出鞘，风已先寒。", "art": "res://assets/art/cards/m01.png", "effects": [{"type": "attack", "value": 9}]},
    "m02": {"id": "m02", "name": "回风落雁", "type": "剑招", "rarity": 1, "cost": 1, "target": "enemy", "hero": "mo", "desc": "造成 4 点伤害 2 次。", "flavor": "雁字回时，剑光如雨。", "art": "res://assets/art/cards/m02.png", "effects": [{"type": "attack", "value": 4}, {"type": "attack", "value": 4}]},
    "m03": {"id": "m03", "name": "孤鸿剑意", "type": "内功", "rarity": 1, "cost": 1, "target": "self", "hero": "mo", "desc": "获得 2 点力量。", "flavor": "孤鸿照影，一剑一心。", "art": "res://assets/art/cards/m03.png", "effects": [{"type": "status", "target": "self", "status": "strength", "value": 2}]},
    "m04": {"id": "m04", "name": "断水", "type": "剑招", "rarity": 1, "cost": 2, "target": "enemy", "hero": "mo", "desc": "造成 14 点伤害，施加 1 层易伤。", "flavor": "抽刀断水，剑意所至，水不流。", "art": "res://assets/art/cards/m04.png", "effects": [{"type": "attack", "value": 14}, {"type": "status", "target": "opponent", "status": "vulnerable", "value": 1}]},
    "m05": {"id": "m05", "name": "残影", "type": "身法", "rarity": 1, "cost": 1, "target": "self", "hero": "mo", "desc": "获得 8 点护盾。若本回合已打出过【剑招】，额外获得 4 点护盾。", "flavor": "影落三处，人已在天涯。", "art": "res://assets/art/cards/m05.png", "effects": [{"type": "block", "value": 8}, {"type": "block", "value": 4, "cond": {"type": "played_type", "value": "剑招", "min": 1}}]},
    "m06": {"id": "m06", "name": "剑荡八方", "type": "剑招", "rarity": 2, "cost": 2, "target": "enemy", "hero": "mo", "desc": "造成 7 点伤害 2 次。若本回合已打出 3 张牌，再造成 5 点伤害。", "flavor": "一剑既出，八面皆惊。", "art": "res://assets/art/cards/m06.png", "effects": [{"type": "attack", "value": 7}, {"type": "attack", "value": 7}, {"type": "attack", "value": 5, "cond": {"type": "played_at_least", "value": 3}}]},
    "m07": {"id": "m07", "name": "以气御剑", "type": "剑招", "rarity": 2, "cost": 1, "target": "enemy", "hero": "mo", "desc": "造成 6 点伤害。若本回合已打出 2 张牌，额外造成 4 点伤害。", "flavor": "气为剑骨，意为剑锋。", "art": "res://assets/art/cards/m07.png", "effects": [{"type": "attack", "value": 6}, {"type": "attack", "value": 4, "cond": {"type": "played_at_least", "value": 2}}]},
    "m08": {"id": "m08", "name": "孤注一掷", "type": "剑招", "rarity": 2, "cost": 2, "target": "enemy", "hero": "mo", "desc": "造成 18 点伤害，失去 3 点气血。", "flavor": "这一剑，押上性命与荣光。", "art": "res://assets/art/cards/m08.png", "effects": [{"type": "attack", "value": 18}, {"type": "lose_hp", "value": 3}]},
    "m09": {"id": "m09", "name": "心剑通明", "type": "内功", "rarity": 2, "cost": 0, "target": "self", "hero": "mo", "desc": "抽 2 张牌，失去 2 点气血。", "flavor": "心若无尘，剑自通明。", "art": "res://assets/art/cards/m09.png", "effects": [{"type": "draw", "value": 2}, {"type": "lose_hp", "value": 2}]},
    "m10": {"id": "m10", "name": "万剑归宗", "type": "剑招", "rarity": 3, "cost": 3, "target": "enemy", "hero": "mo", "desc": "造成 6 点伤害 3 次。消耗。", "flavor": "万剑归宗，天地肃然。", "art": "res://assets/art/cards/m10.png", "effects": [{"type": "attack", "value": 6}, {"type": "attack", "value": 6}, {"type": "attack", "value": 6}], "exhaust": true},
    # ---- 苏青鸾 · 10 ----
    "s01": {"id": "s01", "name": "银针渡穴", "type": "丹术", "rarity": 0, "cost": 1, "target": "enemy", "hero": "su", "desc": "造成 4 点伤害，施加 2 层中毒。", "flavor": "一针入穴，生死由心。", "art": "res://assets/art/cards/s01.png", "effects": [{"type": "attack", "value": 4}, {"type": "status", "target": "opponent", "status": "poison", "value": 2}]},
    "s02": {"id": "s02", "name": "淬毒", "type": "丹术", "rarity": 0, "cost": 1, "target": "enemy", "hero": "su", "desc": "施加 4 层中毒。", "flavor": "见血封喉，莫问姓名。", "art": "res://assets/art/cards/s02.png", "effects": [{"type": "status", "target": "opponent", "status": "poison", "value": 4}]},
    "s03": {"id": "s03", "name": "腐骨掌", "type": "丹术", "rarity": 1, "cost": 1, "target": "enemy", "hero": "su", "desc": "造成 5 点伤害。若敌方已中毒，额外施加 3 层中毒。", "flavor": "掌落无声，骨已成灰。", "art": "res://assets/art/cards/s03.png", "effects": [{"type": "attack", "value": 5}, {"type": "status", "target": "opponent", "status": "poison", "value": 3, "cond": {"type": "status", "target": "opponent", "status": "poison", "min": 1}}]},
    "s04": {"id": "s04", "name": "青囊渡", "type": "丹术", "rarity": 1, "cost": 1, "target": "self", "hero": "su", "desc": "回复 7 点气血，抽 1 张牌。", "flavor": "青囊济世，一草一木皆是慈悲。", "art": "res://assets/art/cards/s04.png", "effects": [{"type": "heal", "value": 7}, {"type": "draw", "value": 1}]},
    "s05": {"id": "s05", "name": "金针截脉", "type": "丹术", "rarity": 1, "cost": 1, "target": "enemy", "hero": "su", "desc": "施加 2 层虚弱，抽 1 张牌。", "flavor": "金针三寸，截断周天。", "art": "res://assets/art/cards/s05.png", "effects": [{"type": "status", "target": "opponent", "status": "weak", "value": 2}, {"type": "draw", "value": 1}]},
    "s06": {"id": "s06", "name": "毒经", "type": "内功", "rarity": 1, "cost": 1, "target": "self", "hero": "su", "desc": "获得 1 点力量。若敌方已中毒，再获得 1 点力量。", "flavor": "墨字如蛊，读之入骨。", "art": "res://assets/art/cards/s06.png", "effects": [{"type": "status", "target": "self", "status": "strength", "value": 1}, {"type": "status", "target": "self", "status": "strength", "value": 1, "cond": {"type": "status", "target": "opponent", "status": "poison", "min": 1}}]},
    "s07": {"id": "s07", "name": "以毒攻毒", "type": "丹术", "rarity": 2, "cost": 1, "target": "enemy", "hero": "su", "desc": "造成 4 点伤害。若敌方已中毒，再造成 10 点伤害并回复 3 点气血。", "flavor": "以彼之毒，还彼之身。", "art": "res://assets/art/cards/s07.png", "effects": [{"type": "attack", "value": 4}, {"type": "attack", "value": 10, "cond": {"type": "status", "target": "opponent", "status": "poison", "min": 1}}, {"type": "heal", "value": 3, "cond": {"type": "status", "target": "opponent", "status": "poison", "min": 1}}]},
    "s08": {"id": "s08", "name": "五毒蚀心", "type": "丹术", "rarity": 2, "cost": 2, "target": "enemy", "hero": "su", "desc": "施加 6 层中毒。若敌方已中毒，额外施加 4 层中毒。", "flavor": "五毒环心，蚀骨销魂。", "art": "res://assets/art/cards/s08.png", "effects": [{"type": "status", "target": "opponent", "status": "poison", "value": 6}, {"type": "status", "target": "opponent", "status": "poison", "value": 4, "cond": {"type": "status", "target": "opponent", "status": "poison", "min": 1}}]},
    "s09": {"id": "s09", "name": "百草回春", "type": "丹术", "rarity": 2, "cost": 1, "target": "self", "hero": "su", "desc": "回复 5 点气血，获得 2 层回春。", "flavor": "枯木逢春，百草生辉。", "art": "res://assets/art/cards/s09.png", "effects": [{"type": "heal", "value": 5}, {"type": "status", "target": "self", "status": "regen", "value": 2}]},
    "s10": {"id": "s10", "name": "万蛊噬心", "type": "丹术", "rarity": 3, "cost": 3, "target": "enemy", "hero": "su", "desc": "造成 5 点伤害 2 次，施加 8 层中毒。消耗。", "flavor": "万蛊归一，噬心夺魄。", "art": "res://assets/art/cards/s10.png", "effects": [{"type": "attack", "value": 5}, {"type": "attack", "value": 5}, {"type": "status", "target": "opponent", "status": "poison", "value": 8}], "exhaust": true},
    # ---- 清尘子 · 10 ----
    "q01": {"id": "q01", "name": "引雷符", "type": "符法", "rarity": 0, "cost": 1, "target": "enemy", "hero": "qing", "desc": "造成 8 点伤害。", "flavor": "符落惊雷，邪祟退散。", "art": "res://assets/art/cards/q01.png", "effects": [{"type": "attack", "value": 8}]},
    "q02": {"id": "q02", "name": "五行护身", "type": "符法", "rarity": 0, "cost": 1, "target": "self", "hero": "qing", "desc": "获得 8 点护盾。", "flavor": "五行相生，护我周全。", "art": "res://assets/art/cards/q02.png", "effects": [{"type": "block", "value": 8}]},
    "q03": {"id": "q03", "name": "太极劲", "type": "符法", "rarity": 1, "cost": 1, "target": "enemy", "hero": "qing", "desc": "造成 4 点伤害，获得 4 点护盾。", "flavor": "阴阳流转，四两拨千斤。", "art": "res://assets/art/cards/q03.png", "effects": [{"type": "attack", "value": 4}, {"type": "block", "value": 4}]},
    "q04": {"id": "q04", "name": "八卦阵", "type": "符法", "rarity": 1, "cost": 2, "target": "self", "hero": "qing", "desc": "获得 12 点护盾，抽 1 张牌。", "flavor": "一卦既成，八方皆伏。", "art": "res://assets/art/cards/q04.png", "effects": [{"type": "block", "value": 12}, {"type": "draw", "value": 1}]},
    "q05": {"id": "q05", "name": "净天地神咒", "type": "符法", "rarity": 1, "cost": 1, "target": "self", "hero": "qing", "desc": "清除自身负面状态，回复 4 点气血，抽 1 张牌。", "flavor": "天地清明，万秽不侵。", "art": "res://assets/art/cards/q05.png", "effects": [{"type": "cleanse"}, {"type": "heal", "value": 4}, {"type": "draw", "value": 1}]},
    "q06": {"id": "q06", "name": "五雷正法", "type": "符法", "rarity": 2, "cost": 2, "target": "enemy", "hero": "qing", "desc": "造成 5 点伤害 2 次，施加 1 层易伤。", "flavor": "五雷齐至，正法长存。", "art": "res://assets/art/cards/q06.png", "effects": [{"type": "attack", "value": 5}, {"type": "attack", "value": 5}, {"type": "status", "target": "opponent", "status": "vulnerable", "value": 1}]},
    "q07": {"id": "q07", "name": "定身咒", "type": "符法", "rarity": 2, "cost": 1, "target": "enemy", "hero": "qing", "desc": "使敌方定身 1 回合，抽 1 张牌。", "flavor": "符锁其身，寸步难行。", "art": "res://assets/art/cards/q07.png", "effects": [{"type": "status", "target": "opponent", "status": "stun", "value": 1}, {"type": "draw", "value": 1}]},
    "q08": {"id": "q08", "name": "天罡护体", "type": "内功", "rarity": 2, "cost": 1, "target": "self", "hero": "qing", "desc": "获得 2 点力量，获得 4 点护盾。", "flavor": "天罡照命，星斗护身。", "art": "res://assets/art/cards/q08.png", "effects": [{"type": "status", "target": "self", "status": "strength", "value": 2}, {"type": "block", "value": 4}]},
    "q09": {"id": "q09", "name": "雷法·天罚", "type": "符法", "rarity": 2, "cost": 2, "target": "enemy", "hero": "qing", "desc": "造成 12 点伤害。若敌方有易伤，额外造成 6 点伤害。", "flavor": "天罚降世，罪无可赦。", "art": "res://assets/art/cards/q09.png", "effects": [{"type": "attack", "value": 12}, {"type": "attack", "value": 6, "cond": {"type": "status", "target": "opponent", "status": "vulnerable", "min": 1}}]},
    "q10": {"id": "q10", "name": "万法归宗", "type": "符法", "rarity": 3, "cost": 3, "target": "enemy", "hero": "qing", "desc": "造成 5 点伤害 3 次，获得 6 点护盾。消耗。", "flavor": "万法同归，一宗相传。", "art": "res://assets/art/cards/q10.png", "effects": [{"type": "attack", "value": 5}, {"type": "attack", "value": 5}, {"type": "attack", "value": 5}, {"type": "block", "value": 6}], "exhaust": true}
}

const INGREDIENTS: Dictionary = {
    "chilingzhi": {"id": "chilingzhi", "name": "赤灵芝", "rarity": 0, "color": "#d8684f", "art": "res://assets/art/items/ingredients/chilingzhi.png", "desc": "赤如丹火，生于古松根下，补气养元。", "flavor": "三百年一遇，采之不易。"},
    "hantanlian": {"id": "hantanlian", "name": "寒潭莲", "rarity": 0, "color": "#8db6d7", "art": "res://assets/art/items/ingredients/hantanlian.png", "desc": "生于寒潭深处，花瓣凝霜，性寒而清心。", "flavor": "潭水无波，莲开无声。"},
    "zhusha": {"id": "zhusha", "name": "朱砂", "rarity": 0, "color": "#d64a3c", "art": "res://assets/art/items/ingredients/zhusha.png", "desc": "至阳之矿，色如凝血，镇邪安神。", "flavor": "一点朱砂，可镇山河。"},
    "leijimu": {"id": "leijimu", "name": "雷击木", "rarity": 1, "color": "#d8b365", "art": "res://assets/art/items/ingredients/leijimu.png", "desc": "遭天雷劈中而未焚尽的古木，内蕴残雷。", "flavor": "木中藏雷，一触即鸣。"},
    "xuejiecao": {"id": "xuejiecao", "name": "血竭草", "rarity": 0, "color": "#bd4b55", "art": "res://assets/art/items/ingredients/xuejiecao.png", "desc": "叶脉如血，活血生肌，亦可引毒入药。", "flavor": "草叶滴血，莫轻采。"},
    "shedacao": {"id": "shedacao", "name": "蛇涎草", "rarity": 1, "color": "#7ea568", "art": "res://assets/art/items/ingredients/shedacao.png", "desc": "花叶如蛇信，沾之麻痒，是炼毒的上好药引。", "flavor": "草叶无牙，却能咬人。"},
    "xuantiesha": {"id": "xuantiesha", "name": "玄铁砂", "rarity": 1, "color": "#94a5b5", "art": "res://assets/art/items/ingredients/xuantiesha.png", "desc": "沉于寒泉底的黑铁砂，坚筋骨、固本元。", "flavor": "千锤百炼，方得玄铁。"},
    "wugenshui": {"id": "wugenshui", "name": "无根水", "rarity": 1, "color": "#9fd0c9", "art": "res://assets/art/items/ingredients/wugenshui.png", "desc": "未落地的雨水，纯净轻盈，可涤浊气。", "flavor": "不沾尘土，不染因果。"},
    "jiaogu": {"id": "jiaogu", "name": "蛟骨", "rarity": 2, "color": "#d3d2b6", "art": "res://assets/art/items/ingredients/jiaogu.png", "desc": "化蛟之骨，莹白如玉，蕴含磅礴生机。", "flavor": "蛟龙一去，白骨长存。"},
    "yuehualu": {"id": "yuehualu", "name": "月华露", "rarity": 2, "color": "#b3c5ee", "art": "res://assets/art/items/ingredients/yuehualu.png", "desc": "月圆之夜凝于莲叶上的露珠，通灵至纯。", "flavor": "一露承月，千年不散。"},
    "dimai": {"id": "dimai", "name": "地脉根", "rarity": 2, "color": "#c2a064", "art": "res://assets/art/items/ingredients/dimai.png", "desc": "盘结于地脉深处的古根，安神定魄，厚土之精。", "flavor": "根须三千丈，连着大地的心跳。"},
    "fenghuangjin": {"id": "fenghuangjin", "name": "凤凰烬", "rarity": 2, "color": "#ee9552", "art": "res://assets/art/items/ingredients/fenghuangjin.png", "desc": "凤凰涅槃后留下的一撮余烬，仍有余温与神性。", "flavor": "浴火者，不负灰烬。"}
}
const INGREDIENT_ORDER: Array = ["chilingzhi", "hantanlian", "zhusha", "leijimu", "xuejiecao", "shedacao", "xuantiesha", "wugenshui", "jiaogu", "yuehualu", "dimai", "fenghuangjin"]

const PILLS: Dictionary = {
    "huichun": {"id": "huichun", "name": "回春丹", "tier": 1, "art": "res://assets/art/items/pills/huichun.png", "desc": "回复 {heal} 点气血。", "params": {"heal": [8, 11, 14, 18]}, "effects": [{"type": "heal", "value": "heal"}], "flavor": "春回大地，一息尚存。"},
    "tiegu": {"id": "tiegu", "name": "铁骨丹", "tier": 1, "art": "res://assets/art/items/pills/tiegu.png", "desc": "获得 {block} 点护盾。", "params": {"block": [8, 11, 14, 18]}, "effects": [{"type": "block", "value": "block"}], "flavor": "一身铁骨，何惧刀兵。"},
    "ningshen": {"id": "ningshen", "name": "凝神丹", "tier": 1, "art": "res://assets/art/items/pills/ningshen.png", "desc": "获得 1 点内力，抽 {draw} 张牌。", "params": {"draw": [1, 1, 2, 2]}, "effects": [{"type": "gain_qi", "value": 1}, {"type": "draw", "value": "draw"}], "flavor": "心凝形释，神与物游。"},
    "cuidu": {"id": "cuidu", "name": "淬毒丹", "tier": 1, "art": "res://assets/art/items/pills/cuidu.png", "desc": "施加 {poison} 层中毒。", "params": {"poison": [4, 5, 6, 8]}, "effects": [{"type": "status", "target": "opponent", "status": "poison", "value": "poison"}], "flavor": "一点碧色，百毒不侵者亦惧。"},
    "lieyang": {"id": "lieyang", "name": "烈阳丹", "tier": 1, "art": "res://assets/art/items/pills/lieyang.png", "desc": "获得 {strength} 点力量。", "params": {"strength": [2, 2, 3, 4]}, "effects": [{"type": "status", "target": "self", "status": "strength", "value": "strength"}], "flavor": "烈阳入腹，剑气自生。"},
    "qingxin": {"id": "qingxin", "name": "清心丹", "tier": 1, "art": "res://assets/art/items/pills/qingxin.png", "desc": "清除自身负面状态，回复 {heal} 点气血，抽 {draw} 张牌。", "params": {"heal": [4, 6, 8, 10], "draw": [1, 1, 2, 2]}, "effects": [{"type": "cleanse"}, {"type": "heal", "value": "heal"}, {"type": "draw", "value": "draw"}], "flavor": "一念清心，百忧皆散。"},
    "juqi": {"id": "juqi", "name": "聚气丹", "tier": 2, "art": "res://assets/art/items/pills/juqi.png", "desc": "获得 2 点内力，抽 {draw} 张牌。", "params": {"draw": [1, 1, 2, 2]}, "effects": [{"type": "gain_qi", "value": 2}, {"type": "draw", "value": "draw"}], "flavor": "气聚丹田，周天自转。"},
    "wudu": {"id": "wudu", "name": "五毒丹", "tier": 2, "art": "res://assets/art/items/pills/wudu.png", "desc": "施加 {poison} 层中毒和 {weak} 层虚弱。", "params": {"poison": [6, 8, 10, 13], "weak": [1, 1, 2, 2]}, "effects": [{"type": "status", "target": "opponent", "status": "poison", "value": "poison"}, {"type": "status", "target": "opponent", "status": "weak", "value": "weak"}], "flavor": "五毒相融，蚀骨无声。"},
    "longxue": {"id": "longxue", "name": "龙血丹", "tier": 2, "art": "res://assets/art/items/pills/longxue.png", "desc": "回复 {heal} 点气血，获得 {strength} 点力量。", "params": {"heal": [12, 16, 20, 26], "strength": [2, 2, 3, 3]}, "effects": [{"type": "heal", "value": "heal"}, {"type": "status", "target": "self", "status": "strength", "value": "strength"}], "flavor": "蛟龙之血，沸腾如江。"},
    "pozhan": {"id": "pozhan", "name": "破障丹", "tier": 2, "art": "res://assets/art/items/pills/pozhan.png", "desc": "抽 {draw} 张牌，获得 {regen} 层回春。", "params": {"draw": [2, 2, 3, 3], "regen": [2, 2, 3, 3]}, "effects": [{"type": "draw", "value": "draw"}, {"type": "status", "target": "self", "status": "regen", "value": "regen"}], "flavor": "拨云见日，心障自开。"},
    "xuanyuan": {"id": "xuanyuan", "name": "玄元丹", "tier": 3, "art": "res://assets/art/items/pills/xuanyuan.png", "desc": "获得 {strength} 点力量、{regen} 层回春和 {block} 点护盾。", "params": {"strength": [2, 2, 3, 3], "regen": [2, 2, 3, 3], "block": [10, 14, 18, 22]}, "effects": [{"type": "status", "target": "self", "status": "strength", "value": "strength"}, {"type": "status", "target": "self", "status": "regen", "value": "regen"}, {"type": "block", "value": "block"}], "flavor": "玄之又玄，众妙之门。"},
    "jiuzhuan": {"id": "jiuzhuan", "name": "九转还魂丹", "tier": 3, "art": "res://assets/art/items/pills/jiuzhuan.png", "desc": "回复 {heal} 点气血，清除自身负面状态，获得 {regen} 层回春。", "params": {"heal": [22, 28, 34, 42], "regen": [2, 2, 3, 3]}, "effects": [{"type": "heal", "value": "heal"}, {"type": "cleanse"}, {"type": "status", "target": "self", "status": "regen", "value": "regen"}], "flavor": "九转丹成，阎王也要让三分。"},
    "taiyi": {"id": "taiyi", "name": "太乙金丹", "tier": 3, "art": "res://assets/art/items/pills/taiyi.png", "desc": "获得 2 点内力，抽 {draw} 张牌，获得 {strength} 点力量。", "params": {"draw": [2, 2, 3, 3], "strength": [3, 3, 4, 5]}, "effects": [{"type": "gain_qi", "value": 2}, {"type": "draw", "value": "draw"}, {"type": "status", "target": "self", "status": "strength", "value": "strength"}], "flavor": "一粒金丹吞入腹，始知我命不由天。"}
}
const PILL_ORDER: Array = ["huichun", "tiegu", "ningshen", "cuidu", "lieyang", "qingxin", "juqi", "wudu", "longxue", "pozhan", "xuanyuan", "jiuzhuan", "taiyi"]
const QUALITY_NAMES: Array = ["凡品", "良品", "上品", "绝品"]
const QUALITY_COLORS: Array = ["#b9b4a6", "#7fcaa7", "#bb9bea", "#f2cf7f"]

const RECIPES: Array = [
    {"id": "huichun", "pill_id": "huichun", "ingredients": ["chilingzhi", "hantanlian"], "fire": "wen", "tier": 1},
    {"id": "tiegu", "pill_id": "tiegu", "ingredients": ["xuantiesha", "chilingzhi"], "fire": "wen", "tier": 1},
    {"id": "ningshen", "pill_id": "ningshen", "ingredients": ["zhusha", "hantanlian"], "fire": "wenwu", "tier": 1},
    {"id": "cuidu", "pill_id": "cuidu", "ingredients": ["shedacao", "xuejiecao"], "fire": "wu", "tier": 1},
    {"id": "lieyang", "pill_id": "lieyang", "ingredients": ["zhusha", "leijimu"], "fire": "wu", "tier": 1},
    {"id": "qingxin", "pill_id": "qingxin", "ingredients": ["hantanlian", "wugenshui"], "fire": "wen", "tier": 1},
    {"id": "juqi", "pill_id": "juqi", "ingredients": ["leijimu", "hantanlian", "zhusha"], "fire": "wenwu", "tier": 2},
    {"id": "wudu", "pill_id": "wudu", "ingredients": ["shedacao", "xuejiecao", "xuantiesha"], "fire": "wu", "tier": 2},
    {"id": "longxue", "pill_id": "longxue", "ingredients": ["jiaogu", "chilingzhi", "xuejiecao"], "fire": "wu", "tier": 2},
    {"id": "pozhan", "pill_id": "pozhan", "ingredients": ["wugenshui", "yuehualu", "hantanlian"], "fire": "wen", "tier": 2},
    {"id": "xuanyuan", "pill_id": "xuanyuan", "ingredients": ["yuehualu", "dimai", "xuantiesha"], "fire": "wenwu", "tier": 3},
    {"id": "jiuzhuan", "pill_id": "jiuzhuan", "ingredients": ["fenghuangjin", "jiaogu", "yuehualu"], "fire": "wu", "tier": 3},
    {"id": "taiyi", "pill_id": "taiyi", "ingredients": ["fenghuangjin", "yuehualu", "dimai"], "fire": "wenwu", "tier": 3}
]

const FIRES: Dictionary = {
    "wen": {"id": "wen", "name": "文火", "icon": "res://assets/art/ui/fire_wen.png", "color": "#e3a86d", "desc": "温养药性。适合回春、护体、清心之丹。"},
    "wu": {"id": "wu", "name": "武火", "icon": "res://assets/art/ui/fire_wu.png", "color": "#ec6e49", "desc": "猛火催发。适合淬毒、烈阳、龙血之丹。"},
    "wenwu": {"id": "wenwu", "name": "文武火", "icon": "res://assets/art/ui/fire_wenwu.png", "color": "#dfc77e", "desc": "刚柔并济。适合凝神、聚气、玄元之丹。"}
}
const FIRE_ORDER: Array = ["wen", "wu", "wenwu"]

const NODE_PATHS: Dictionary = {
    "ren": {"id": "ren", "name": "任脉", "motto": "气海归元 · 固本培元", "color": "#8ec7b3", "desc": "主一身气血与护盾。", "nodes": ["a1", "a2", "a3"]},
    "du": {"id": "du", "name": "督脉", "motto": "剑意通神 · 一往无前", "color": "#d8b36b", "desc": "主剑意与攻击，杀伐凌厉。", "nodes": ["b1", "b2", "b3"]},
    "chong": {"id": "chong", "name": "冲脉", "motto": "丹灵入道 · 周流不息", "color": "#b09be6", "desc": "主丹道、灵机与抽牌。", "nodes": ["c1", "c2", "c3"]}
}
const NODE_PATH_ORDER: Array = ["ren", "du", "chong"]
const CULTIVATION_NODES: Array = [
    {"id": "a1", "path": "ren", "name": "气海", "cost": 15, "requires": "", "icon": "qi", "desc": "最大气血 +8。", "effects": {"max_hp": 8}},
    {"id": "a2", "path": "ren", "name": "关元", "cost": 25, "requires": "a1", "icon": "block", "desc": "战斗开始时获得 4 点护盾。", "effects": {"start_block": 4}},
    {"id": "a3", "path": "ren", "name": "膻中", "cost": 40, "requires": "a2", "icon": "regen", "desc": "战斗开始时获得 2 层回春。", "effects": {"start_regen": 2}},
    {"id": "b1", "path": "du", "name": "命门", "cost": 20, "requires": "", "icon": "sword", "desc": "所有攻击伤害 +1。", "effects": {"attack_bonus": 1}},
    {"id": "b2", "path": "du", "name": "大椎", "cost": 30, "requires": "b1", "icon": "sword", "desc": "每回合第一张【剑招】牌伤害 +4。", "effects": {"first_attack_bonus": 4}},
    {"id": "b3", "path": "du", "name": "百会", "cost": 40, "requires": "b2", "icon": "strength", "desc": "战斗开始时获得 2 点力量。", "effects": {"start_strength": 2}},
    {"id": "c1", "path": "chong", "name": "明堂", "cost": 15, "requires": "", "icon": "pill", "desc": "每次服用丹药时，额外回复 3 点气血。", "effects": {"pill_heal": 3}},
    {"id": "c2", "path": "chong", "name": "神庭", "cost": 25, "requires": "c1", "icon": "poison", "desc": "战斗开始时，敌方获得 3 层中毒。", "effects": {"enemy_start_poison": 3}},
    {"id": "c3", "path": "chong", "name": "玉枕", "cost": 45, "requires": "c2", "icon": "meditate", "desc": "每回合额外抽 1 张牌。", "effects": {"draw_bonus": 1}}
]

const REALMS: Array = [
    {"min": 0, "name": "凡尘", "subtitle": "未入修行之门", "color": "#a8b5b1"},
    {"min": 1, "name": "炼气", "subtitle": "引气入体，周天初通", "color": "#8ec7b3"},
    {"min": 3, "name": "筑基", "subtitle": "道基已立，气贯百脉", "color": "#9dc5e6"},
    {"min": 6, "name": "金丹", "subtitle": "一粒金丹，我命由我", "color": "#e6c77a"},
    {"min": 9, "name": "元婴", "subtitle": "一梦千年，神游太虚", "color": "#d9a8ef"}
]

const STATUS_INFO: Dictionary = {
    "strength": {"id": "strength", "name": "力量", "icon": "res://assets/art/ui/strength.png", "color": "#e9b55f", "desc": "每段攻击伤害 +N。"},
    "poison": {"id": "poison", "name": "中毒", "icon": "res://assets/art/ui/poison.png", "color": "#a98bdb", "desc": "回合开始时失去 N 点气血（无视护盾），随后层数 -1。"},
    "vulnerable": {"id": "vulnerable", "name": "易伤", "icon": "res://assets/art/ui/vulnerable.png", "color": "#e67760", "desc": "受到的攻击伤害 +50%，回合结束时层数 -1。"},
    "weak": {"id": "weak", "name": "虚弱", "icon": "res://assets/art/ui/weak.png", "color": "#9b9c8d", "desc": "造成的攻击伤害 -25%，回合结束时层数 -1。"},
    "regen": {"id": "regen", "name": "回春", "icon": "res://assets/art/ui/regen.png", "color": "#7ecfa2", "desc": "回合开始时回复 N 点气血，随后层数 -1。"},
    "stun": {"id": "stun", "name": "定身", "icon": "res://assets/art/ui/stun.png", "color": "#e7cf88", "desc": "跳过下一个回合。"}
}
const STATUS_ORDER: Array = ["strength", "poison", "vulnerable", "weak", "regen", "stun"]

const CARD_TYPES: Dictionary = {
    "剑招": {"name": "剑招", "color": "#e06855", "bg": "#3b1c1c", "icon": "sword"},
    "身法": {"name": "身法", "color": "#82c7b8", "bg": "#173334", "icon": "meditate"},
    "内功": {"name": "内功", "color": "#dfbd7b", "bg": "#342a18", "icon": "strength"},
    "符法": {"name": "符法", "color": "#b6a7ec", "bg": "#28203c", "icon": "scroll"},
    "丹术": {"name": "丹术", "color": "#8ecb87", "bg": "#1d3324", "icon": "herb"}
}
const RARITY_NAMES: Array = ["凡品", "良品", "上品", "绝品"]
const RARITY_COLORS: Array = ["#c7c1b2", "#7dcba9", "#bea0ec", "#f2cf80"]
const RARITY_WEIGHTS: Array = [6.0, 7.0, 5.0, 2.0]

const STARTING_INGREDIENTS: Dictionary = {"chilingzhi": 3, "hantanlian": 3, "zhusha": 2, "leijimu": 2, "xuejiecao": 1, "shedacao": 1}
const STARTING_XP: int = 20
const STARTING_PLAYER_NAME: String = "无名少侠"

const RUMORS: Array = [
    "江湖传闻：竹林深处近来常有刀客拦路，过路商旅苦不堪言。",
    "丹房老掌柜说，十三张丹方里藏着一条长生路，只给肯下功夫的人看。",
    "血月崖上夜夜有火光，山下的猎户都不敢往那边去。",
    "常言道：练剑先练心，炼丹先炼性。心急的人，炉子会炸。",
    "三花聚顶，五气朝元。任督二脉一通，江湖便再无拦路之人。",
    "五毒门的阿紫最近在竹林里采药，笑里藏毒，莫要轻信。",
    "有人说，落雁镇的夜半钟声，是从一场醒不来的武侠梦里传出来的。",
    "丹药虽好，每回合却只能服一枚。贪多嚼不烂，小心走火入魔。"
]
const ENDING_TITLE: String = "一梦江湖"
const ENDING_PARAGRAPHS: Array = [
    "血月落尽，长夜将明。",
    "焰罗刹的业火在你身前熄灭。她看着你，忽然笑了：『原来，真有人能走到这里。』",
    "崖下云海翻涌，落雁镇的灯火在很远的地方亮着。你收剑入鞘，忽觉这一路刀光剑影，竟像极了一场很长很长的梦。",
    "梦中有人问你：何为江湖？",
    "你说：一壶酒，一炉丹，一柄不肯低头的剑；还有一群虽败犹敬的对手。",
    "晨钟响过，天光破晓。武侠梦未醒，而你的江湖，才刚刚开始。"
]

# ============ 查询 / 工具函数 ============

static func get_hero(id: String) -> Dictionary:
    return HEROES.get(id, {})

static func get_enemy(id: String) -> Dictionary:
    return ENEMIES.get(id, {})

static func get_card(id: String) -> Dictionary:
    return CARDS.get(id, {})

static func get_ingredient(id: String) -> Dictionary:
    return INGREDIENTS.get(id, {})

static func get_pill(id: String) -> Dictionary:
    return PILLS.get(id, {})

static func get_recipe(id: String) -> Dictionary:
    for r in RECIPES:
        if r.get("id", "") == id:
            return r
    return {}

static func get_node(id: String) -> Dictionary:
    for n in CULTIVATION_NODES:
        if n.get("id", "") == id:
            return n
    return {}

static func get_recipe_for_pill(pill_id: String) -> Dictionary:
    for r in RECIPES:
        if r.get("pill_id", "") == pill_id:
            return r
    return {}

static func hero_start_deck(hero_id: String) -> Array:
    var h: Dictionary = get_hero(hero_id)
    return (h.get("start_deck", []) as Array).duplicate()

static func get_pill_effects(pill_id: String, quality: int = 0) -> Array:
    var pill: Dictionary = get_pill(pill_id)
    var out: Array = []
    var q: int = clampi(quality, 0, 3)
    var params: Dictionary = pill.get("params", {})
    for e in pill.get("effects", []):
        var ee: Dictionary = (e as Dictionary).duplicate(true)
        if ee.get("value") is String:
            var key: String = str(ee["value"])
            var arr: Array = params.get(key, [])
            if arr.size() > 0:
                ee["value"] = int(arr[mini(q, arr.size() - 1)])
        out.append(ee)
    return out

static func get_pill_description(pill_id: String, quality: int = 0) -> String:
    var pill: Dictionary = get_pill(pill_id)
    var d: String = str(pill.get("desc", ""))
    var q: int = clampi(quality, 0, 3)
    var params: Dictionary = pill.get("params", {})
    for key in params:
        var arr: Array = params[key]
        if arr.size() > 0:
            d = d.replace("{" + str(key) + "}", str(arr[mini(q, arr.size() - 1)]))
    return d

static func get_pill_quality_span(pill_id: String) -> String:
    var pill: Dictionary = get_pill(pill_id)
    var parts: Array = []
    for q in range(4):
        parts.append("%s %s" % [QUALITY_NAMES[q], get_pill_description(pill_id, q)])
    return "\n".join(parts)

static func _sorted_ids(ids: Array) -> Array:
    var out: Array = []
    for x in ids:
        out.append(str(x))
    out.sort()
    return out

static func match_recipe(ingredient_ids: Array) -> Dictionary:
    var want: Array = _sorted_ids(ingredient_ids)
    for r in RECIPES:
        var have: Array = _sorted_ids(r.get("ingredients", []))
        if have.size() != want.size():
            continue
        var same: bool = true
        for i in range(have.size()):
            if have[i] != want[i]:
                same = false
                break
        if same:
            return r
    return {}

static func recipe_ingredient_text(recipe: Dictionary) -> String:
    var names: Array = []
    for iid in recipe.get("ingredients", []):
        names.append(str(get_ingredient(str(iid)).get("name", iid)))
    return " + ".join(names)

static func get_enemy_reward_ingredients(enemy_id: String) -> Dictionary:
    var e: Dictionary = get_enemy(enemy_id)
    var rw: Dictionary = e.get("rewards", {})
    var out: Dictionary = {}
    for k in rw.get("ingredients", {}):
        out[k] = int(out.get(k, 0)) + int(rw["ingredients"][k])
    return out

static func get_enemy_first_extra(enemy_id: String) -> Dictionary:
    var e: Dictionary = get_enemy(enemy_id)
    return (e.get("rewards", {}).get("first_extra", {}) as Dictionary).duplicate(true)

static func get_realm(unlocked_count: int) -> Dictionary:
    var chosen: Dictionary = REALMS[0]
    for r in REALMS:
        if unlocked_count >= int(r["min"]):
            chosen = r
    return chosen

static func reward_pool_for(hero_id: String) -> Array:
    var pool: Array = []
    for id in CARDS:
        var c: Dictionary = CARDS[id]
        if c.get("hero", "neutral") == hero_id or c.get("hero", "neutral") == "neutral":
            pool.append(id)
    return pool

static func roll_card_rewards(hero_id: String, rng: RandomNumberGenerator, count: int = 3) -> Array:
    var pool: Array = reward_pool_for(hero_id)
    var picked: Array = []
    while picked.size() < count and pool.size() > 0:
        var total: float = 0.0
        for cid in pool:
            total += float(RARITY_WEIGHTS[clampi(int(CARDS[cid].get("rarity", 0)), 0, 3)])
        var roll: float = rng.randf() * total
        var choose_i: int = 0
        for i in range(pool.size()):
            roll -= float(RARITY_WEIGHTS[clampi(int(CARDS[pool[i]].get("rarity", 0)), 0, 3)])
            if roll <= 0.0:
                choose_i = i
                break
        picked.append(pool[choose_i])
        pool.remove_at(choose_i)
    return picked

static func describe_effects_preview(effects: Array, strength: int = 0, weak: bool = false, vulnerable: bool = false, ignore_block: bool = false) -> String:
    var pieces: Array = []
    for e in effects:
        var typ: String = str(e.get("type", ""))
        var v: int = int(e.get("value", 0))
        if typ == "attack":
            var d: int = v + strength
            if weak:
                d = int(floor(d * 0.75))
            if vulnerable:
                d = int(floor(d * 1.5))
            pieces.append(("无视护盾，" if e.get("ignore_block", false) else "") + "造成 %d 点伤害" % d)
        elif typ == "block": pieces.append("获得 %d 点护盾" % v)
        elif typ == "heal": pieces.append("回复 %d 点气血" % v)
        elif typ == "draw": pieces.append("抽 %d 张牌" % v)
        elif typ == "gain_qi": pieces.append("获得 %d 点内力" % v)
        elif typ == "cleanse": pieces.append("清除自身负面状态")
        elif typ == "lose_hp": pieces.append("失去 %d 点气血" % v)
        elif typ == "status":
            var si: Dictionary = STATUS_INFO.get(str(e.get("status", "")), {})
            pieces.append("施加 %d 层%s" % [v, str(si.get("name", e.get("status", "")))])
    return "，".join(pieces)
