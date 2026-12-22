extends RefCounted
class_name ExpansionData

## 《一个武侠梦》v1.1 扩展数据：修炼等级、矿物、装备、工具、装扮、装饰、灵宝、秘境、新灵兽、商肆。
## 纯数据 + 静态查询，不依赖场景树。

const QUALITY_MULT: Array = [1.0, 1.25, 1.5, 1.8]
const BONUS_ORDER: Array = ["max_hp", "start_block", "start_regen", "attack_bonus", "first_attack_bonus", "start_strength", "pill_heal", "enemy_start_poison", "draw_bonus"]
const BONUS_NAMES: Dictionary = {
    "max_hp": "最大气血", "start_block": "开局护盾", "start_regen": "开局回春", "attack_bonus": "攻击伤害",
    "first_attack_bonus": "首剑伤害", "start_strength": "开局力量", "pill_heal": "服丹回复",
    "enemy_start_poison": "开局施毒", "draw_bonus": "额外抽牌"
}
const SLOT_NAMES: Dictionary = {"weapon": "兵器", "armor": "护甲", "accessory": "佩饰"}
const SLOT_ORDER: Array = ["weapon", "armor", "accessory"]
const COSMETIC_SLOT_NAMES: Dictionary = {"title": "称号", "frame": "头像框", "cloak": "披风"}
const SHOP_CATEGORIES: Array = [
    {"id": "materials", "name": "百草矿物", "desc": "药材与矿物，修行百业之基"},
    {"id": "tools", "name": "百工器具", "desc": "百炼锤、灵药碾、寻宝罗盘、商贾算盘"},
    {"id": "equipment", "name": "神兵宝匣", "desc": "开匣得随机兵器、护甲或佩饰"},
    {"id": "cosmetics", "name": "侠客装扮", "desc": "称号、头像框、披风，行走江湖的体面"},
    {"id": "decor", "name": "洞府装饰", "desc": "一盏灯、一幅画，落雁镇也有归处"}
]
const HERB_PRICES: Dictionary = {"chilingzhi": 14, "hantanlian": 14, "zhusha": 14, "leijimu": 22, "xuejiecao": 14, "shedacao": 22, "xuantiesha": 22, "wugenshui": 22, "jiaogu": 36, "yuehualu": 36, "dimai": 36, "fenghuangjin": 48}
const CHESTS: Array = [
    {"sku": "chest:basic", "name": "凡铁兵匣", "price": 70, "tier": 0, "quality_cap": 1, "desc": "开启获得一件随机兵器、护甲或佩饰（凡品~良品）。", "art": "res://assets/art/ui/anvil.png"},
    {"sku": "chest:mid", "name": "百炼兵匣", "price": 140, "tier": 1, "quality_cap": 2, "desc": "开启获得一件随机装备（良品~上品）。", "art": "res://assets/art/ui/anvil.png"},
    {"sku": "chest:high", "name": "天工兵匣", "price": 260, "tier": 2, "quality_cap": 3, "desc": "开启获得一件随机神兵（上品~绝品）。", "art": "res://assets/art/ui/anvil.png"}
]
const STARTING_COINS: int = 80
const STARTING_MINERALS: Dictionary = {"tiemeng": 2, "chitong": 1}
const STARTING_FATE: int = 0
const MINERALS: Dictionary = {
  "tiemeng": {
    "id": "tiemeng",
    "name": "铁矿石",
    "rarity": 0,
    "color": "#9aa2aa",
    "price": 14,
    "art": "res://assets/art/items/minerals/tiemeng.png",
    "desc": "山间常见的铁矿石，质地粗砺，是打造兵器的入门材料。",
    "flavor": "凡铁百炼，亦可成锋。"
  },
  "chitong": {
    "id": "chitong",
    "name": "赤铜矿",
    "rarity": 0,
    "color": "#c9764c",
    "price": 16,
    "art": "res://assets/art/items/minerals/chitong.png",
    "desc": "赤红如霞的铜矿石，炉火一炼便泛出暖光。",
    "flavor": "赤铜入炉，霞光满室。"
  },
  "xuantie": {
    "id": "xuantie",
    "name": "玄铁矿",
    "rarity": 1,
    "color": "#6e8399",
    "price": 28,
    "art": "res://assets/art/items/minerals/xuantie.png",
    "desc": "沉于寒泉底的黑铁矿，坚重无比，寻常炉火难化。",
    "flavor": "千锤百炼，方得玄铁。"
  },
  "hanyin": {
    "id": "hanyin",
    "name": "寒银矿",
    "rarity": 1,
    "color": "#bed7e6",
    "price": 32,
    "art": "res://assets/art/items/minerals/hanyin.png",
    "desc": "寒潭银砂凝成的矿脉，触手生凉，可镇心火。",
    "flavor": "银辉照夜，寒气凝锋。"
  },
  "lingyu": {
    "id": "lingyu",
    "name": "灵玉原石",
    "rarity": 2,
    "color": "#8fcfaa",
    "price": 50,
    "art": "res://assets/art/items/minerals/lingyu.png",
    "desc": "蕴含灵气的玉矿原石，玉质温润，常作高阶佩饰的灵引。",
    "flavor": "石中藏玉，玉中藏灵。"
  },
  "xingyun": {
    "id": "xingyun",
    "name": "星陨铁",
    "rarity": 2,
    "color": "#8c8ad8",
    "price": 60,
    "art": "res://assets/art/items/minerals/xingyun.png",
    "desc": "天外陨星坠地留下的铁核，泛着幽紫星纹。",
    "flavor": "星落成铁，一击惊鸿。"
  },
  "longlin": {
    "id": "longlin",
    "name": "龙鳞石",
    "rarity": 3,
    "color": "#d8a95e",
    "price": 85,
    "art": "res://assets/art/items/minerals/longlin.png",
    "desc": "传说蛟龙蜕鳞处凝成的金鳞石，坚不可摧，是神兵之基。",
    "flavor": "一鳞半甲，伏虎降龙。"
  }
}
const MINERALS_ORDER: Array = ["tiemeng","chitong","xuantie","hanyin","lingyu","xingyun","longlin"]
const MINERAL_ORDER: Array = MINERALS_ORDER

const EQUIPMENT: Dictionary = {
  "eq_qingfeng": {
    "id": "eq_qingfeng",
    "name": "青锋剑",
    "slot": "weapon",
    "rarity": 0,
    "art": "res://assets/art/items/equipment/eq_qingfeng.png",
    "desc": "一柄轻灵长剑，剑锋泛着淡淡青芒。",
    "flavor": "风过青锋，雁落无声。",
    "effects": {
      "attack_bonus": 1
    },
    "recipe": {
      "minerals": {
        "tiemeng": 2,
        "chitong": 1
      },
      "coins": 20
    }
  },
  "eq_chitong": {
    "id": "eq_chitong",
    "name": "赤铜重剑",
    "slot": "weapon",
    "rarity": 1,
    "art": "res://assets/art/items/equipment/eq_chitong.png",
    "desc": "赤铜重铸的宽刃大剑，先声夺人。",
    "flavor": "一剑开山，赤霞满天。",
    "effects": {
      "first_attack_bonus": 3
    },
    "recipe": {
      "minerals": {
        "chitong": 2,
        "xuantie": 1
      },
      "coins": 30
    }
  },
  "eq_xuantie": {
    "id": "eq_xuantie",
    "name": "玄铁软甲",
    "slot": "armor",
    "rarity": 1,
    "art": "res://assets/art/items/equipment/eq_xuantie.png",
    "desc": "以玄铁丝编成的软甲，轻便而坚韧。",
    "flavor": "甲藏玄铁，心如磐石。",
    "effects": {
      "max_hp": 10
    },
    "recipe": {
      "minerals": {
        "xuantie": 2,
        "tiemeng": 1
      },
      "coins": 30
    }
  },
  "eq_hanyin": {
    "id": "eq_hanyin",
    "name": "寒银护心镜",
    "slot": "accessory",
    "rarity": 1,
    "art": "res://assets/art/items/equipment/eq_hanyin.png",
    "desc": "寒银铸就的护心镜，逢战先护心脉。",
    "flavor": "寒光一点，护住方寸。",
    "effects": {
      "start_block": 4
    },
    "recipe": {
      "minerals": {
        "hanyin": 2,
        "chitong": 1
      },
      "coins": 30
    }
  },
  "eq_xingyun": {
    "id": "eq_xingyun",
    "name": "星陨剑",
    "slot": "weapon",
    "rarity": 2,
    "art": "res://assets/art/items/equipment/eq_xingyun.png",
    "desc": "星陨铁锻造的灵剑，出鞘时有星屑流转。",
    "flavor": "携星入剑，锋芒动天。",
    "effects": {
      "attack_bonus": 2,
      "first_attack_bonus": 3
    },
    "recipe": {
      "minerals": {
        "xingyun": 2,
        "xuantie": 2,
        "hanyin": 1
      },
      "coins": 60
    }
  },
  "eq_lingyu": {
    "id": "eq_lingyu",
    "name": "灵玉坠",
    "slot": "accessory",
    "rarity": 2,
    "art": "res://assets/art/items/equipment/eq_lingyu.png",
    "desc": "灵玉雕成的坠饰，温养气血，生生不息。",
    "flavor": "玉润心明，生机自生。",
    "effects": {
      "start_regen": 2,
      "max_hp": 4
    },
    "recipe": {
      "minerals": {
        "lingyu": 2,
        "hanyin": 1
      },
      "coins": 50
    }
  },
  "eq_longlin": {
    "id": "eq_longlin",
    "name": "龙鳞甲",
    "slot": "armor",
    "rarity": 3,
    "art": "res://assets/art/items/equipment/eq_longlin.png",
    "desc": "龙鳞石与玄铁叠锻的宝甲，刀枪难入。",
    "flavor": "龙鳞覆身，万刃不侵。",
    "effects": {
      "max_hp": 16,
      "start_block": 3
    },
    "recipe": {
      "minerals": {
        "longlin": 2,
        "xingyun": 1,
        "xuantie": 2
      },
      "coins": 70
    }
  },
  "eq_zhaodan": {
    "id": "eq_zhaodan",
    "name": "照胆珠",
    "slot": "accessory",
    "rarity": 3,
    "art": "res://assets/art/items/equipment/eq_zhaodan.png",
    "desc": "悬于腰间的宝珠，照胆明心，临阵不乱。",
    "flavor": "宝珠照胆，方寸自明。",
    "effects": {
      "start_strength": 1,
      "draw_bonus": 1
    },
    "recipe": {
      "minerals": {
        "lingyu": 2,
        "longlin": 1,
        "xingyun": 1
      },
      "coins": 80
    }
  }
}
const EQUIPMENT_ORDER: Array = ["eq_qingfeng","eq_chitong","eq_xuantie","eq_hanyin","eq_xingyun","eq_lingyu","eq_longlin","eq_zhaodan"]

const TOOLS: Dictionary = {
  "tool_hammer": {
    "id": "tool_hammer",
    "name": "百炼锤",
    "price": 120,
    "art": "res://assets/art/items/tools/tool_hammer.png",
    "effect_key": "forge_quality",
    "desc": "打造装备时，上品与绝品出现率提高 10%。",
    "flavor": "千锤落定，神兵始成。"
  },
  "tool_grind": {
    "id": "tool_grind",
    "name": "灵药碾",
    "price": 100,
    "art": "res://assets/art/items/tools/tool_grind.png",
    "effect_key": "alchemy_quality",
    "desc": "炼制丹药时，高品质丹药出现率提高 5%。",
    "flavor": "细碾慢磨，药性自融。"
  },
  "tool_compass": {
    "id": "tool_compass",
    "name": "寻宝罗盘",
    "price": 140,
    "art": "res://assets/art/items/tools/tool_compass.png",
    "effect_key": "trial_bonus",
    "desc": "秘境中的机缘与资源收益提高 20%。",
    "flavor": "盘针所指，灵机自现。"
  },
  "tool_ledger": {
    "id": "tool_ledger",
    "name": "商贾算盘",
    "price": 110,
    "art": "res://assets/art/items/tools/tool_ledger.png",
    "effect_key": "shop_bonus",
    "desc": "商肆买入价 -10%，出售价 +10%。",
    "flavor": "算珠一响，黄金万两。"
  }
}
const TOOLS_ORDER: Array = ["tool_hammer","tool_grind","tool_compass","tool_ledger"]

const COSMETICS: Dictionary = {
  "cos_title_jianghu": {
    "id": "cos_title_jianghu",
    "name": "称号「江湖客」",
    "slot": "title",
    "price": 60,
    "color": "#d9d2bd",
    "art": "res://assets/art/items/cosmetics/cos_title_jianghu.png",
    "desc": "行遍江湖，处处是客。"
  },
  "cos_title_guhong": {
    "id": "cos_title_guhong",
    "name": "称号「孤鸿客」",
    "slot": "title",
    "price": 140,
    "color": "#e05a48",
    "art": "res://assets/art/items/cosmetics/cos_title_guhong.png",
    "desc": "独来独往，一剑孤鸿。"
  },
  "cos_title_zhaixing": {
    "id": "cos_title_zhaixing",
    "name": "称号「摘星客」",
    "slot": "title",
    "price": 220,
    "color": "#bb9bea",
    "art": "res://assets/art/items/cosmetics/cos_title_zhaixing.png",
    "desc": "手可摘星，心向苍穹。"
  },
  "cos_frame_zhuying": {
    "id": "cos_frame_zhuying",
    "name": "头像框「竹影」",
    "slot": "frame",
    "price": 80,
    "color": "#7fcaa7",
    "art": "res://assets/art/items/cosmetics/cos_frame_zhuying.png",
    "desc": "清风竹影，潇洒自持。"
  },
  "cos_frame_denglong": {
    "id": "cos_frame_denglong",
    "name": "头像框「灯火」",
    "slot": "frame",
    "price": 120,
    "color": "#e6c77a",
    "art": "res://assets/art/items/cosmetics/cos_frame_denglong.png",
    "desc": "万家灯火，照我归途。"
  },
  "cos_frame_xueyue": {
    "id": "cos_frame_xueyue",
    "name": "头像框「血月」",
    "slot": "frame",
    "price": 180,
    "color": "#e05a48",
    "art": "res://assets/art/items/cosmetics/cos_frame_xueyue.png",
    "desc": "血月当空，剑意纵横。"
  },
  "cos_cloak_qingshan": {
    "id": "cos_cloak_qingshan",
    "name": "披风「青衫」",
    "slot": "cloak",
    "price": 90,
    "color": "#7fcaa7",
    "art": "res://assets/art/items/cosmetics/cos_cloak_qingshan.png",
    "desc": "一袭青衫，落拓江湖。"
  },
  "cos_cloak_chixia": {
    "id": "cos_cloak_chixia",
    "name": "披风「赤霞」",
    "slot": "cloak",
    "price": 160,
    "color": "#e05a48",
    "art": "res://assets/art/items/cosmetics/cos_cloak_chixia.png",
    "desc": "赤霞披肩，快意恩仇。"
  }
}
const COSMETIC_ORDER: Array = ["cos_title_jianghu","cos_title_guhong","cos_title_zhaixing","cos_frame_zhuying","cos_frame_denglong","cos_frame_xueyue","cos_cloak_qingshan","cos_cloak_chixia"]

const DECOR: Dictionary = {
  "decor_lantern": {
    "id": "decor_lantern",
    "name": "青铜灯",
    "price": 70,
    "art": "res://assets/art/items/decor/decor_lantern.png",
    "desc": "一盏古旧的青铜灯，灯芯长明。"
  },
  "decor_scroll": {
    "id": "decor_scroll",
    "name": "寒江独钓图",
    "price": 90,
    "art": "res://assets/art/items/decor/decor_scroll.png",
    "desc": "水墨长卷，一舟一笠一蓑衣。"
  },
  "decor_incense": {
    "id": "decor_incense",
    "name": "博山香炉",
    "price": 120,
    "art": "res://assets/art/items/decor/decor_incense.png",
    "desc": "烟气袅袅，满室清宁。"
  },
  "decor_sword": {
    "id": "decor_sword",
    "name": "壁上君子剑",
    "price": 170,
    "art": "res://assets/art/items/decor/decor_sword.png",
    "desc": "悬于壁上的古剑，不鸣则已。"
  }
}
const DECOR_ORDER: Array = ["decor_lantern","decor_scroll","decor_incense","decor_sword"]

const TREASURES: Dictionary = {
  "treasure_qingmu": {
    "id": "treasure_qingmu",
    "name": "青木灵珠",
    "rarity": 1,
    "art": "res://assets/art/items/treasures/treasure_qingmu.png",
    "desc": "青萝灵谷深处的百年灵珠，蕴着草木生机。",
    "effects": {
      "start_regen": 1
    }
  },
  "treasure_chiyan": {
    "id": "treasure_chiyan",
    "name": "赤焰精魄",
    "rarity": 2,
    "art": "res://assets/art/items/treasures/treasure_chiyan.png",
    "desc": "熔窟火脉凝成的精魄，令兵刃先声夺人。",
    "effects": {
      "first_attack_bonus": 2
    }
  },
  "treasure_xuanbing": {
    "id": "treasure_xuanbing",
    "name": "玄冰玉魄",
    "rarity": 2,
    "art": "res://assets/art/items/treasures/treasure_xuanbing.png",
    "desc": "玄冰寒渊里的玉魄，临战时化作护身寒甲。",
    "effects": {
      "start_block": 3
    }
  },
  "treasure_xingyun": {
    "id": "treasure_xingyun",
    "name": "星陨残片",
    "rarity": 3,
    "art": "res://assets/art/items/treasures/treasure_xingyun.png",
    "desc": "陨星残片，灵光流转，可启灵智。",
    "effects": {
      "draw_bonus": 1
    }
  },
  "treasure_taixu": {
    "id": "treasure_taixu",
    "name": "太虚剑意",
    "rarity": 3,
    "art": "res://assets/art/items/treasures/treasure_taixu.png",
    "desc": "太虚古墟遗下的一缕剑意，无招无形。",
    "effects": {
      "attack_bonus": 2
    }
  }
}
const TREASURE_ORDER: Array = ["treasure_qingmu","treasure_chiyan","treasure_xuanbing","treasure_xingyun","treasure_taixu"]

const CULTIVATION_LEVELS: Array = [
  {
    "level": 1,
    "name": "凡尘",
    "min": 0,
    "subtitle": "未入修行之门",
    "color": "#a8b5b1"
  },
  {
    "level": 2,
    "name": "炼气",
    "min": 20,
    "subtitle": "引气入体，周天初通",
    "color": "#8ec7b3"
  },
  {
    "level": 3,
    "name": "筑基",
    "min": 50,
    "subtitle": "道基已立，气贯百脉",
    "color": "#9dc5e6"
  },
  {
    "level": 4,
    "name": "金丹",
    "min": 90,
    "subtitle": "一粒金丹，我命由我",
    "color": "#e6c77a"
  },
  {
    "level": 5,
    "name": "元婴",
    "min": 140,
    "subtitle": "一梦千年，神游太虚",
    "color": "#d9a8ef"
  },
  {
    "level": 6,
    "name": "化神",
    "min": 200,
    "subtitle": "神与道合，念动风雷",
    "color": "#d0a0e8"
  },
  {
    "level": 7,
    "name": "炼虚",
    "min": 280,
    "subtitle": "炼虚合道，纳天地于胸",
    "color": "#e0a96e"
  },
  {
    "level": 8,
    "name": "合体",
    "min": 380,
    "subtitle": "身与道合，万法归一",
    "color": "#e57e6f"
  },
  {
    "level": 9,
    "name": "大乘",
    "min": 500,
    "subtitle": "大乘之境，一法通万法",
    "color": "#f0c76d"
  },
  {
    "level": 10,
    "name": "渡劫",
    "min": 650,
    "subtitle": "雷火加身，劫后见我",
    "color": "#f4d489"
  },
  {
    "level": 11,
    "name": "羽化",
    "min": 830,
    "subtitle": "羽化登仙，逍遥物外",
    "color": "#bfe8ff"
  },
  {
    "level": 12,
    "name": "登仙",
    "min": 1050,
    "subtitle": "此身已入自在天",
    "color": "#ffffff"
  }
]

const TRIALS: Array = [
  {
    "id": "trial_qingluo",
    "name": "青萝灵谷",
    "subtitle": "Lv.1–2 · 初涉灵境",
    "level_min": 1,
    "level_max": 2,
    "color": "#7fbf8e",
    "bg": "res://assets/art/backgrounds/battle_bamboo.png",
    "desc": "青萝遍野，灵鹿出没。适合初入修行之人的试炼之地，药草丰茂，机缘浅淡。",
    "beast_normal": "beast_1",
    "beast_boss": "beast_1b",
    "treasure": "treasure_qingmu",
    "resources": {
      "ingredients": [
        "chilingzhi",
        "hantanlian",
        "xuejiecao"
      ],
      "minerals": [
        "tiemeng",
        "chitong"
      ],
      "equipment_pool": [
        "eq_qingfeng",
        "eq_chitong",
        "eq_xuantie",
        "eq_hanyin"
      ]
    },
    "fate_range": [
      6,
      10
    ],
    "coins_range": [
      18,
      30
    ],
    "equipment_chance": 0.25,
    "treasure_chance": 0.3,
    "quality_cap": 1,
    "node_count": 5,
    "event_key": "qingluo"
  },
  {
    "id": "trial_chiyan",
    "name": "赤焰熔窟",
    "subtitle": "Lv.3–4 · 火脉秘境",
    "level_min": 3,
    "level_max": 4,
    "color": "#e47b54",
    "bg": "res://assets/art/backgrounds/battle_temple.png",
    "desc": "地火奔涌的熔窟，火蜥盘踞。矿脉赤红，兵坯上佳，亦藏赤焰精魄。",
    "beast_normal": "beast_2",
    "beast_boss": "beast_2b",
    "treasure": "treasure_chiyan",
    "resources": {
      "ingredients": [
        "zhusha",
        "leijimu",
        "shedacao"
      ],
      "minerals": [
        "chitong",
        "xuantie",
        "hanyin"
      ],
      "equipment_pool": [
        "eq_chitong",
        "eq_xuantie",
        "eq_hanyin",
        "eq_xingyun"
      ]
    },
    "fate_range": [
      9,
      15
    ],
    "coins_range": [
      28,
      45
    ],
    "equipment_chance": 0.35,
    "treasure_chance": 0.35,
    "quality_cap": 2,
    "node_count": 5,
    "event_key": "chiyan"
  },
  {
    "id": "trial_xuanbing",
    "name": "玄冰寒渊",
    "subtitle": "Lv.5–6 · 寒渊秘境",
    "level_min": 5,
    "level_max": 6,
    "color": "#8ccbe8",
    "bg": "res://assets/art/backgrounds/battle_cliff.png",
    "desc": "寒渊万丈，霜蛟潜游。寒银灵玉遍布崖壁，冰魄寒光照彻心脉。",
    "beast_normal": "beast_3",
    "beast_boss": "beast_3b",
    "treasure": "treasure_xuanbing",
    "resources": {
      "ingredients": [
        "hantanlian",
        "wugenshui",
        "yuehualu"
      ],
      "minerals": [
        "hanyin",
        "lingyu",
        "xuantie"
      ],
      "equipment_pool": [
        "eq_xuantie",
        "eq_hanyin",
        "eq_lingyu",
        "eq_xingyun"
      ]
    },
    "fate_range": [
      12,
      20
    ],
    "coins_range": [
      40,
      65
    ],
    "equipment_chance": 0.4,
    "treasure_chance": 0.4,
    "quality_cap": 2,
    "node_count": 5,
    "event_key": "xuanbing"
  },
  {
    "id": "trial_xingyun",
    "name": "星陨古战",
    "subtitle": "Lv.7–8 · 星陨秘境",
    "level_min": 7,
    "level_max": 8,
    "color": "#9b94ef",
    "bg": "res://assets/art/backgrounds/battle_cliff.png",
    "desc": "天外陨星坠落之处，古战场杀气未散。银甲星狼啸月，星陨铁与灵玉散落其间。",
    "beast_normal": "beast_4",
    "beast_boss": "beast_4b",
    "treasure": "treasure_xingyun",
    "resources": {
      "ingredients": [
        "jiaogu",
        "dimai",
        "leijimu"
      ],
      "minerals": [
        "xingyun",
        "lingyu",
        "hanyin"
      ],
      "equipment_pool": [
        "eq_xingyun",
        "eq_lingyu",
        "eq_longlin",
        "eq_zhaodan"
      ]
    },
    "fate_range": [
      16,
      26
    ],
    "coins_range": [
      60,
      90
    ],
    "equipment_chance": 0.5,
    "treasure_chance": 0.45,
    "quality_cap": 3,
    "node_count": 6,
    "event_key": "xingyun"
  },
  {
    "id": "trial_taixu",
    "name": "太虚古墟",
    "subtitle": "Lv.9–12 · 太虚秘境",
    "level_min": 9,
    "level_max": 12,
    "color": "#d9a8ef",
    "bg": "res://assets/art/backgrounds/battle_cliff.png",
    "desc": "太虚古墟，万法归寂。剑灵不灭，墟主坐镇，唯有登堂入室者方能叩问此间大道。",
    "beast_normal": "beast_5",
    "beast_boss": "beast_5b",
    "treasure": "treasure_taixu",
    "resources": {
      "ingredients": [
        "fenghuangjin",
        "yuehualu",
        "jiaogu"
      ],
      "minerals": [
        "longlin",
        "xingyun",
        "lingyu"
      ],
      "equipment_pool": [
        "eq_xingyun",
        "eq_lingyu",
        "eq_longlin",
        "eq_zhaodan"
      ]
    },
    "fate_range": [
      22,
      35
    ],
    "coins_range": [
      85,
      130
    ],
    "equipment_chance": 0.6,
    "treasure_chance": 0.55,
    "quality_cap": 3,
    "node_count": 6,
    "event_key": "taixu"
  }
]
const TRIAL_ORDER: Array = ["trial_qingluo","trial_chiyan","trial_xuanbing","trial_xingyun","trial_taixu"]

const ENEMY_UNITS: Dictionary = {
  "beast_1": {
    "id": "beast_1",
    "name": "青萝鹿灵",
    "title": "青萝灵谷 · 灵兽",
    "hp": 30,
    "portrait": "res://assets/art/enemies/beast_1_portrait.png",
    "face": "res://assets/art/enemies/beast_1_face.png",
    "background": "res://assets/art/backgrounds/battle_bamboo.png",
    "quote": "呦呦鹿鸣，食野之苹。",
    "desc": "青萝灵谷中吸收月华而生的鹿灵，看似温顺，受惊时会以鹿角冲撞来敌。",
    "intents": {
      "horn": {
        "id": "horn",
        "name": "鹿角冲撞",
        "icon": "sword",
        "desc": "造成 5 点伤害。",
        "effects": [
          {
            "type": "attack",
            "value": 5
          }
        ]
      },
      "guard": {
        "id": "guard",
        "name": "灵草护体",
        "icon": "block",
        "desc": "获得 5 点护盾，获得 1 点力量。",
        "effects": [
          {
            "type": "block",
            "value": 5
          },
          {
            "type": "status",
            "target": "self",
            "status": "strength",
            "value": "1"
          }
        ]
      },
      "leap": {
        "id": "leap",
        "name": "踏溪连踢",
        "icon": "sword",
        "desc": "造成 3 点伤害 2 次。",
        "effects": [
          {
            "type": "attack",
            "value": 3
          },
          {
            "type": "attack",
            "value": 3
          }
        ]
      }
    },
    "pattern": [
      "horn",
      "guard",
      "leap"
    ],
    "specials": []
  },
  "beast_1b": {
    "id": "beast_1b",
    "name": "青萝木魈",
    "title": "青萝灵谷 · 谷主",
    "hp": 44,
    "portrait": "res://assets/art/enemies/beast_1_portrait.png",
    "face": "res://assets/art/enemies/beast_1_face.png",
    "background": "res://assets/art/backgrounds/battle_bamboo.png",
    "quote": "古木成魈，一岁一枯荣。",
    "desc": "青萝灵谷古木成精所化的木魈，根须如鞭，心地却并不坏，只是守着谷中灵物不放。",
    "intents": {
      "branch": {
        "id": "branch",
        "name": "古木枝击",
        "icon": "sword",
        "desc": "造成 6 点伤害。",
        "effects": [
          {
            "type": "attack",
            "value": 6
          }
        ]
      },
      "root": {
        "id": "root",
        "name": "盘根守御",
        "icon": "block",
        "desc": "获得 7 点护盾，获得 1 点力量。",
        "effects": [
          {
            "type": "block",
            "value": 7
          },
          {
            "type": "status",
            "target": "self",
            "status": "strength",
            "value": "1"
          }
        ]
      },
      "smash": {
        "id": "smash",
        "name": "裂地根鞭",
        "icon": "sword",
        "desc": "造成 4 点伤害 2 次。",
        "effects": [
          {
            "type": "attack",
            "value": 4
          },
          {
            "type": "attack",
            "value": 4
          }
        ]
      },
      "sap": {
        "id": "sap",
        "name": "汲取生机",
        "icon": "sword",
        "desc": "造成 4 点伤害，获得 2 层回春。",
        "effects": [
          {
            "type": "attack",
            "value": 4
          },
          {
            "type": "status",
            "target": "self",
            "status": "regen",
            "value": 2
          }
        ]
      }
    },
    "pattern": [
      "branch",
      "root",
      "smash",
      "sap"
    ],
    "specials": []
  },
  "beast_2": {
    "id": "beast_2",
    "name": "赤焰火蜥",
    "title": "赤焰熔窟 · 灵兽",
    "hp": 46,
    "portrait": "res://assets/art/enemies/beast_2_portrait.png",
    "face": "res://assets/art/enemies/beast_2_face.png",
    "background": "res://assets/art/backgrounds/battle_temple.png",
    "quote": "嘶——赤焰焚身，熔金化铁。",
    "desc": "赤焰熔窟的火蜥，鳞片里流淌着地火，吐息灼热。",
    "intents": {
      "claw": {
        "id": "claw",
        "name": "火爪",
        "icon": "sword",
        "desc": "造成 7 点伤害。",
        "effects": [
          {
            "type": "attack",
            "value": 7
          }
        ]
      },
      "spit": {
        "id": "spit",
        "name": "烈焰吐息",
        "icon": "poison",
        "desc": "造成 6 点伤害，施加 2 层中毒。",
        "effects": [
          {
            "type": "attack",
            "value": 6
          },
          {
            "type": "status",
            "target": "opponent",
            "status": "poison",
            "value": 2
          }
        ]
      },
      "tail": {
        "id": "tail",
        "name": "熔尾横扫",
        "icon": "sword",
        "desc": "造成 4 点伤害 2 次。",
        "effects": [
          {
            "type": "attack",
            "value": 4
          },
          {
            "type": "attack",
            "value": 4
          }
        ]
      }
    },
    "pattern": [
      "claw",
      "spit",
      "tail"
    ],
    "specials": []
  },
  "beast_2b": {
    "id": "beast_2b",
    "name": "熔岩巨傀",
    "title": "赤焰熔窟 · 守窟者",
    "hp": 64,
    "portrait": "res://assets/art/enemies/beast_2_portrait.png",
    "face": "res://assets/art/enemies/beast_2_face.png",
    "background": "res://assets/art/backgrounds/battle_temple.png",
    "quote": "岩熔为躯，火脉为心。",
    "desc": "熔窟地火与玄岩凝成的巨傀，行动迟缓，但每一拳都带着滚烫岩浆。",
    "intents": {
      "punch": {
        "id": "punch",
        "name": "熔岩重拳",
        "icon": "sword",
        "desc": "造成 10 点伤害。",
        "effects": [
          {
            "type": "attack",
            "value": 10
          }
        ]
      },
      "shell": {
        "id": "shell",
        "name": "岩壳护体",
        "icon": "block",
        "desc": "获得 12 点护盾。",
        "effects": [
          {
            "type": "block",
            "value": 12
          }
        ]
      },
      "magma": {
        "id": "magma",
        "name": "岩浆喷涌",
        "icon": "vulnerable",
        "desc": "造成 5 点伤害 2 次，施加 1 层易伤。",
        "effects": [
          {
            "type": "attack",
            "value": 5
          },
          {
            "type": "attack",
            "value": 5
          },
          {
            "type": "status",
            "target": "opponent",
            "status": "vulnerable",
            "value": 1
          }
        ]
      }
    },
    "pattern": [
      "punch",
      "shell",
      "magma"
    ],
    "specials": []
  },
  "beast_3": {
    "id": "beast_3",
    "name": "玄冰霜蛟",
    "title": "玄冰寒渊 · 灵兽",
    "hp": 60,
    "portrait": "res://assets/art/enemies/beast_3_portrait.png",
    "face": "res://assets/art/enemies/beast_3_face.png",
    "background": "res://assets/art/backgrounds/battle_cliff.png",
    "quote": "寒渊万里，霜蛟无痕。",
    "desc": "寒渊底栖息的霜蛟，鳞甲覆冰，吐息成霜。",
    "intents": {
      "bite": {
        "id": "bite",
        "name": "寒霜噬咬",
        "icon": "sword",
        "desc": "造成 9 点伤害。",
        "effects": [
          {
            "type": "attack",
            "value": 9
          }
        ]
      },
      "frost": {
        "id": "frost",
        "name": "霜息",
        "icon": "weak",
        "desc": "造成 4 点伤害 2 次，施加 1 层虚弱。",
        "effects": [
          {
            "type": "attack",
            "value": 4
          },
          {
            "type": "attack",
            "value": 4
          },
          {
            "type": "status",
            "target": "opponent",
            "status": "weak",
            "value": 1
          }
        ]
      },
      "scale": {
        "id": "scale",
        "name": "冰鳞护体",
        "icon": "block",
        "desc": "获得 8 点护盾，获得 2 层回春。",
        "effects": [
          {
            "type": "block",
            "value": 8
          },
          {
            "type": "status",
            "target": "self",
            "status": "regen",
            "value": 2
          }
        ]
      }
    },
    "pattern": [
      "bite",
      "frost",
      "scale"
    ],
    "specials": []
  },
  "beast_3b": {
    "id": "beast_3b",
    "name": "寒渊冰魄",
    "title": "玄冰寒渊 · 渊主",
    "hp": 84,
    "portrait": "res://assets/art/enemies/beast_3_portrait.png",
    "face": "res://assets/art/enemies/beast_3_face.png",
    "background": "res://assets/art/backgrounds/battle_cliff.png",
    "quote": "冰封千年，一念成魄。",
    "desc": "寒渊冰魄，寒渊深处千年不化的冰魄化灵，掌中寒气能封住对手经脉。",
    "intents": {
      "freeze": {
        "id": "freeze",
        "name": "玄冰封脉",
        "icon": "sword",
        "desc": "造成 12 点伤害。",
        "effects": [
          {
            "type": "attack",
            "value": 12
          }
        ]
      },
      "hail": {
        "id": "hail",
        "name": "冰雹乱坠",
        "icon": "vulnerable",
        "desc": "造成 6 点伤害 2 次，施加 1 层易伤。",
        "effects": [
          {
            "type": "attack",
            "value": 6
          },
          {
            "type": "attack",
            "value": 6
          },
          {
            "type": "status",
            "target": "opponent",
            "status": "vulnerable",
            "value": 1
          }
        ]
      },
      "shell": {
        "id": "shell",
        "name": "冰壁",
        "icon": "block",
        "desc": "获得 10 点护盾，获得 1 点力量。",
        "effects": [
          {
            "type": "block",
            "value": 10
          },
          {
            "type": "status",
            "target": "self",
            "status": "strength",
            "value": "1"
          }
        ]
      }
    },
    "pattern": [
      "freeze",
      "hail",
      "shell"
    ],
    "specials": []
  },
  "beast_4": {
    "id": "beast_4",
    "name": "星陨天狼",
    "title": "星陨古战 · 灵兽",
    "hp": 78,
    "portrait": "res://assets/art/enemies/beast_4_portrait.png",
    "face": "res://assets/art/enemies/beast_4_face.png",
    "background": "res://assets/art/backgrounds/battle_cliff.png",
    "quote": "啸月引星，爪裂长空。",
    "desc": "星陨古战场的银毛天狼，吞食陨星碎光而生，孤高傲烈。",
    "intents": {
      "claw": {
        "id": "claw",
        "name": "裂空爪",
        "icon": "sword",
        "desc": "造成 11 点伤害。",
        "effects": [
          {
            "type": "attack",
            "value": 11
          }
        ]
      },
      "howl": {
        "id": "howl",
        "name": "啸月",
        "icon": "strength",
        "desc": "获得 8 点护盾，获得 2 点力量。",
        "effects": [
          {
            "type": "block",
            "value": 8
          },
          {
            "type": "status",
            "target": "self",
            "status": "strength",
            "value": "2"
          }
        ]
      },
      "fang": {
        "id": "fang",
        "name": "噬星连咬",
        "icon": "sword",
        "desc": "造成 6 点伤害 2 次。",
        "effects": [
          {
            "type": "attack",
            "value": 6
          },
          {
            "type": "attack",
            "value": 6
          }
        ]
      }
    },
    "pattern": [
      "claw",
      "howl",
      "fang"
    ],
    "specials": []
  },
  "beast_4b": {
    "id": "beast_4b",
    "name": "陨星巨灵",
    "title": "星陨古战 · 古战残魂",
    "hp": 108,
    "portrait": "res://assets/art/enemies/beast_4_portrait.png",
    "face": "res://assets/art/enemies/beast_4_face.png",
    "background": "res://assets/art/backgrounds/battle_cliff.png",
    "quote": "陨星不落，战魂不灭。",
    "desc": "古战场陨星残念所聚的巨灵，身披星甲，掌御陨火与星尘。",
    "intents": {
      "slam": {
        "id": "slam",
        "name": "陨星坠",
        "icon": "sword",
        "desc": "造成 14 点伤害。",
        "effects": [
          {
            "type": "attack",
            "value": 14
          }
        ]
      },
      "star": {
        "id": "star",
        "name": "星屑风暴",
        "icon": "vulnerable",
        "desc": "造成 7 点伤害 2 次，施加 1 层易伤。",
        "effects": [
          {
            "type": "attack",
            "value": 7
          },
          {
            "type": "attack",
            "value": 7
          },
          {
            "type": "status",
            "target": "opponent",
            "status": "vulnerable",
            "value": 1
          }
        ]
      },
      "guard": {
        "id": "guard",
        "name": "星甲",
        "icon": "block",
        "desc": "获得 12 点护盾，获得 2 点力量。",
        "effects": [
          {
            "type": "block",
            "value": 12
          },
          {
            "type": "status",
            "target": "self",
            "status": "strength",
            "value": "2"
          }
        ]
      }
    },
    "pattern": [
      "slam",
      "star",
      "guard"
    ],
    "specials": []
  },
  "beast_5": {
    "id": "beast_5",
    "name": "太虚剑灵",
    "title": "太虚古墟 · 灵兽",
    "hp": 92,
    "portrait": "res://assets/art/enemies/beast_5_portrait.png",
    "face": "res://assets/art/enemies/beast_5_face.png",
    "background": "res://assets/art/backgrounds/battle_cliff.png",
    "quote": "剑意不灭，太虚为家。",
    "desc": "太虚古墟中一缕不灭剑意所化之灵，不言不语，出剑如电。",
    "intents": {
      "cut": {
        "id": "cut",
        "name": "虚空一斩",
        "icon": "sword",
        "desc": "造成 12 点伤害。",
        "effects": [
          {
            "type": "attack",
            "value": 12
          }
        ]
      },
      "rain": {
        "id": "rain",
        "name": "剑雨",
        "icon": "sword",
        "desc": "造成 6 点伤害 2 次。",
        "effects": [
          {
            "type": "attack",
            "value": 6
          },
          {
            "type": "attack",
            "value": 6
          }
        ]
      },
      "guard": {
        "id": "guard",
        "name": "太虚剑域",
        "icon": "block",
        "desc": "获得 10 点护盾，获得 2 点力量。",
        "effects": [
          {
            "type": "block",
            "value": 10
          },
          {
            "type": "status",
            "target": "self",
            "status": "strength",
            "value": "2"
          }
        ]
      }
    },
    "pattern": [
      "cut",
      "rain",
      "guard"
    ],
    "specials": []
  },
  "beast_5b": {
    "id": "beast_5b",
    "name": "太虚墟主",
    "title": "太虚古墟 · 墟主",
    "hp": 132,
    "portrait": "res://assets/art/enemies/beast_5_portrait.png",
    "face": "res://assets/art/enemies/beast_5_face.png",
    "background": "res://assets/art/backgrounds/battle_cliff.png",
    "quote": "万法归寂，唯我太虚。",
    "desc": "太虚古墟之主，执掌墟中万古剑意，非登堂入室者不可战胜。",
    "intents": {
      "void": {
        "id": "void",
        "name": "太虚一指",
        "icon": "sword",
        "desc": "造成 16 点伤害。",
        "effects": [
          {
            "type": "attack",
            "value": 16
          }
        ]
      },
      "collapse": {
        "id": "collapse",
        "name": "万法崩灭",
        "icon": "sword",
        "desc": "造成 8 点伤害 3 次。",
        "effects": [
          {
            "type": "attack",
            "value": 8
          },
          {
            "type": "attack",
            "value": 8
          },
          {
            "type": "attack",
            "value": 8
          }
        ]
      },
      "regen": {
        "id": "regen",
        "name": "墟生万象",
        "icon": "block",
        "desc": "获得 10 点护盾，获得 2 层回春，获得 1 点力量。",
        "effects": [
          {
            "type": "block",
            "value": 10
          },
          {
            "type": "status",
            "target": "self",
            "status": "strength",
            "value": "1"
          },
          {
            "type": "status",
            "target": "self",
            "status": "regen",
            "value": 2
          }
        ]
      }
    },
    "pattern": [
      "void",
      "collapse",
      "regen"
    ],
    "specials": []
  },
  "duel_1": {
    "id": "duel_1",
    "name": "斗笠刀客",
    "title": "江湖挑战者 · 下战书",
    "hp": 42,
    "portrait": "res://assets/art/enemies/e1_portrait.png",
    "face": "res://assets/art/enemies/e1_face.png",
    "background": "res://assets/art/backgrounds/battle_bamboo.png",
    "quote": "听说你最近风头正盛？敢不敢接我一刀？",
    "desc": "不知从哪冒出来的斗笠刀客，闻你在落雁镇闯出了名号，非要来讨教几招。",
    "intents": {
      "slash": {
        "id": "slash",
        "name": "劈风一刀",
        "icon": "sword",
        "desc": "造成 7 点伤害。",
        "effects": [
          {
            "type": "attack",
            "value": 7
          }
        ]
      },
      "double": {
        "id": "double",
        "name": "连环刀",
        "icon": "sword",
        "desc": "造成 4 点伤害 2 次。",
        "effects": [
          {
            "type": "attack",
            "value": 4
          },
          {
            "type": "attack",
            "value": 4
          }
        ]
      },
      "guard": {
        "id": "guard",
        "name": "横刀",
        "icon": "block",
        "desc": "获得 6 点护盾，获得 1 点力量。",
        "effects": [
          {
            "type": "block",
            "value": 6
          },
          {
            "type": "status",
            "target": "self",
            "status": "strength",
            "value": "1"
          }
        ]
      }
    },
    "pattern": [
      "slash",
      "double",
      "guard"
    ],
    "specials": []
  },
  "duel_2": {
    "id": "duel_2",
    "name": "青衣剑客",
    "title": "江湖挑战者 · 问剑",
    "hp": 56,
    "portrait": "res://assets/art/enemies/e4_portrait.png",
    "face": "res://assets/art/enemies/e4_face.png",
    "background": "res://assets/art/backgrounds/battle_temple.png",
    "quote": "剑不必快，心静则灵。请。",
    "desc": "一位自称云游剑客的青衣人，见你佩剑便停下脚步，说要与你论一论剑道。",
    "intents": {
      "thrust": {
        "id": "thrust",
        "name": "青锋刺",
        "icon": "sword",
        "desc": "造成 9 点伤害。",
        "effects": [
          {
            "type": "attack",
            "value": 9
          }
        ]
      },
      "cloud": {
        "id": "cloud",
        "name": "云影剑",
        "icon": "sword",
        "desc": "造成 5 点伤害 2 次。",
        "effects": [
          {
            "type": "attack",
            "value": 5
          },
          {
            "type": "attack",
            "value": 5
          }
        ]
      },
      "guard": {
        "id": "guard",
        "name": "守剑式",
        "icon": "block",
        "desc": "获得 8 点护盾。",
        "effects": [
          {
            "type": "block",
            "value": 8
          }
        ]
      }
    },
    "pattern": [
      "thrust",
      "cloud",
      "guard"
    ],
    "specials": []
  },
  "duel_3": {
    "id": "duel_3",
    "name": "铁掌武师",
    "title": "江湖挑战者 · 铁掌",
    "hp": 64,
    "portrait": "res://assets/art/enemies/e3_portrait.png",
    "face": "res://assets/art/enemies/e3_face.png",
    "background": "res://assets/art/backgrounds/battle_temple.png",
    "quote": "拳头硬不硬，试过才知道。",
    "desc": "铁掌帮外门武师，听闻你连战连捷，特来掂量掂量你的斤两。",
    "intents": {
      "palm": {
        "id": "palm",
        "name": "铁掌开碑",
        "icon": "sword",
        "desc": "造成 10 点伤害。",
        "effects": [
          {
            "type": "attack",
            "value": 10
          }
        ]
      },
      "guard": {
        "id": "guard",
        "name": "铁布衫",
        "icon": "block",
        "desc": "获得 10 点护盾，获得 1 点力量。",
        "effects": [
          {
            "type": "block",
            "value": 10
          },
          {
            "type": "status",
            "target": "self",
            "status": "strength",
            "value": "1"
          }
        ]
      },
      "shoulder": {
        "id": "shoulder",
        "name": "震山靠",
        "icon": "vulnerable",
        "desc": "造成 5 点伤害 2 次，施加 1 层易伤。",
        "effects": [
          {
            "type": "attack",
            "value": 5
          },
          {
            "type": "attack",
            "value": 5
          },
          {
            "type": "status",
            "target": "opponent",
            "status": "vulnerable",
            "value": 1
          }
        ]
      }
    },
    "pattern": [
      "palm",
      "guard",
      "shoulder"
    ],
    "specials": []
  },
  "duel_4": {
    "id": "duel_4",
    "name": "血衣刺客",
    "title": "江湖挑战者 · 索命",
    "hp": 74,
    "portrait": "res://assets/art/enemies/e5_portrait.png",
    "face": "res://assets/art/enemies/e5_face.png",
    "background": "res://assets/art/backgrounds/battle_bamboo.png",
    "quote": "有人出价买你的命。接招吧。",
    "desc": "血衣楼的独行刺客，素来只认赏金不认人。你不知是谁要买你的命，只能先接下这一战。",
    "intents": {
      "stab": {
        "id": "stab",
        "name": "血刃",
        "icon": "poison",
        "desc": "造成 11 点伤害，施加 2 层中毒。",
        "effects": [
          {
            "type": "attack",
            "value": 11
          },
          {
            "type": "status",
            "target": "opponent",
            "status": "poison",
            "value": 2
          }
        ]
      },
      "flurry": {
        "id": "flurry",
        "name": "残影连刺",
        "icon": "sword",
        "desc": "造成 5 点伤害 2 次。",
        "effects": [
          {
            "type": "attack",
            "value": 5
          },
          {
            "type": "attack",
            "value": 5
          }
        ]
      },
      "shroud": {
        "id": "shroud",
        "name": "血雾",
        "icon": "weak",
        "desc": "获得 6 点护盾，施加 1 层虚弱。",
        "effects": [
          {
            "type": "block",
            "value": 6
          },
          {
            "type": "status",
            "target": "opponent",
            "status": "weak",
            "value": 1
          }
        ]
      }
    },
    "pattern": [
      "stab",
      "flurry",
      "shroud"
    ],
    "specials": []
  }
}
const ENEMY_UNIT_ORDER: Array = ["beast_1","beast_1b","beast_2","beast_2b","beast_3","beast_3b","beast_4","beast_4b","beast_5","beast_5b","duel_1","duel_2","duel_3","duel_4"]


# ============================================================
# 查询函数
# ============================================================
static func bonus_name(key: String) -> String:
    return str(BONUS_NAMES.get(key, key))


static func get_cultivation_info(fate: int) -> Dictionary:
    var f: int = maxi(0, fate)
    var idx: int = 0
    for i in range(CULTIVATION_LEVELS.size()):
        if f >= int(CULTIVATION_LEVELS[i].get("min", 0)):
            idx = i
    var cur: Dictionary = CULTIVATION_LEVELS[idx] as Dictionary
    var is_max: bool = (idx + 1) >= CULTIVATION_LEVELS.size()
    var next_at: int = -1
    var next_name: String = ""
    var span: int = 1
    var val: int = 1
    var prog: float = 1.0
    if not is_max:
        var nxt: Dictionary = CULTIVATION_LEVELS[idx + 1] as Dictionary
        next_at = int(nxt.get("min", 0))
        next_name = str(nxt.get("name", ""))
        span = maxi(1, next_at - int(cur.get("min", 0)))
        val = clampi(f - int(cur.get("min", 0)), 0, span)
        prog = clampf(float(val) / float(span), 0.0, 1.0)
    return {
        "level": int(cur.get("level", idx + 1)), "name": str(cur.get("name", "凡尘")),
        "subtitle": str(cur.get("subtitle", "")), "color": str(cur.get("color", "#a8b5b1")),
        "min": int(cur.get("min", 0)), "next_at": next_at, "next_name": next_name,
        "fate": f, "progress": prog, "progress_value": val, "progress_max": span, "is_max": is_max
    }


static func get_cultivation_level(fate: int) -> int:
    return int(get_cultivation_info(fate).get("level", 1))


static func cycle_enemy_hp_mult(cycle: int) -> float:
    return 1.0 + 0.12 * float(maxi(1, cycle) - 1)


static func cycle_enemy_damage_mult(cycle: int) -> float:
    return 1.0 + 0.08 * float(maxi(1, cycle) - 1)


static func cycle_reward_mult(cycle: int) -> float:
    return 1.0 + 0.25 * float(maxi(1, cycle) - 1)


static func cycle_eq_chance(cycle: int) -> float:
    return minf(0.65, 0.18 + 0.05 * float(maxi(1, cycle) - 1))


static func equipment_bonuses(id: String, quality: int) -> Dictionary:
    var out: Dictionary = {}
    var e: Dictionary = EQUIPMENT.get(id, {}) as Dictionary
    if e.is_empty():
        return out
    var m: float = float(QUALITY_MULT[clampi(quality, 0, 3)])
    var raw: Dictionary = e.get("effects", {}) as Dictionary
    for k in raw:
        var v: int = int(round(float(raw[k]) * m))
        if int(raw[k]) > 0:
            v = maxi(1, v)
        out[str(k)] = v
    return out


static func bonus_text(effects: Dictionary) -> String:
    var parts: Array = []
    for key in BONUS_ORDER:
        if effects.has(key) and int(effects[key]) != 0:
            parts.append("%s +%d" % [bonus_name(str(key)), int(effects[key])])
    return "、".join(PackedStringArray(parts))


static func equipment_description(id: String, quality: int) -> String:
    return bonus_text(equipment_bonuses(id, quality))


static func get_equipment(id: String) -> Dictionary:
    return EQUIPMENT.get(id, {}) as Dictionary


static func get_mineral(id: String) -> Dictionary:
    return MINERALS.get(id, {}) as Dictionary


static func get_treasure(id: String) -> Dictionary:
    return TREASURES.get(id, {}) as Dictionary


static func get_tool(id: String) -> Dictionary:
    return TOOLS.get(id, {}) as Dictionary


static func get_cosmetic(id: String) -> Dictionary:
    return COSMETICS.get(id, {}) as Dictionary


static func get_decor(id: String) -> Dictionary:
    return DECOR.get(id, {}) as Dictionary


static func get_trial(id: String) -> Dictionary:
    for raw in TRIALS:
        if typeof(raw) == TYPE_DICTIONARY and str((raw as Dictionary).get("id", "")) == id:
            return raw as Dictionary
    return {}


static func get_enemy(id: String) -> Dictionary:
    if GameData.ENEMIES.has(id):
        return GameData.ENEMIES[id] as Dictionary
    return ENEMY_UNITS.get(id, {}) as Dictionary


static func trial_by_level(level: int) -> Array:
    var out: Array = []
    for raw in TRIALS:
        var t: Dictionary = raw as Dictionary
        if level >= int(t.get("level_min", 1)) and level <= int(t.get("level_max", 99)):
            out.append(t)
    return out


static func equipment_pool_for_tier(tier: int) -> Array:
    var out: Array = []
    for id in EQUIPMENT_ORDER:
        var r: int = int((EQUIPMENT[str(id)] as Dictionary).get("rarity", 0))
        if (tier <= 0 and r <= 1) or (tier == 1 and r <= 2) or tier >= 2:
            out.append(str(id))
    return out


static func sell_price(kind: String, id: String, quality: int = 0) -> int:
    match kind:
        "ingredient":
            return maxi(1, int(round(float(HERB_PRICES.get(id, 14)) * 0.55)))
        "mineral":
            return maxi(1, int(round(float(get_mineral(id).get("price", 14)) * 0.55)))
        "equipment":
            var e: Dictionary = get_equipment(id)
            var base: int = int(e.get("recipe", {}).get("coins", 20))
            var rarity: int = int(e.get("rarity", 0))
            return maxi(6, int(round(float(base) * 0.6)) + 10 + rarity * 8 + clampi(quality, 0, 3) * 12)
        "cosmetic":
            return maxi(1, int(round(float(get_cosmetic(id).get("price", 60)) * 0.45)))
        "decor":
            return maxi(1, int(round(float(get_decor(id).get("price", 60)) * 0.45)))
        _:
            return 0


static func shop_categories() -> Array:
    return SHOP_CATEGORIES.duplicate(true)


static func shop_items() -> Array:
    var out: Array = []
    for iid in GameData.INGREDIENT_ORDER:
        var id: String = str(iid)
        var ing: Dictionary = GameData.get_ingredient(id)
        if ing.is_empty():
            continue
        out.append({"sku": "herb:" + id, "category": "materials", "kind": "ingredient", "ref": id,
            "name": str(ing.get("name", id)), "price": int(HERB_PRICES.get(id, 14)),
            "desc": str(ing.get("desc", "")), "art": str(ing.get("art", "")), "once": false})
    for mid in MINERAL_ORDER:
        var m: Dictionary = get_mineral(str(mid))
        out.append({"sku": "mineral:" + str(mid), "category": "materials", "kind": "mineral", "ref": str(mid),
            "name": str(m.get("name", mid)), "price": int(m.get("price", 14)),
            "desc": str(m.get("desc", "")), "art": str(m.get("art", "")), "once": false})
    for tid in TOOLS_ORDER:
        var t: Dictionary = get_tool(str(tid))
        out.append({"sku": "tool:" + str(tid), "category": "tools", "kind": "tool", "ref": str(tid),
            "name": str(t.get("name", tid)), "price": int(t.get("price", 100)),
            "desc": str(t.get("desc", "")), "art": str(t.get("art", "")), "once": true})
    for c in CHESTS:
        var ch: Dictionary = c as Dictionary
        out.append({"sku": str(ch.get("sku", "")), "category": "equipment", "kind": "chest", "ref": str(ch.get("sku", "")),
            "name": str(ch.get("name", "")), "price": int(ch.get("price", 70)), "desc": str(ch.get("desc", "")),
            "art": str(ch.get("art", "")), "once": false, "tier": int(ch.get("tier", 0)), "quality_cap": int(ch.get("quality_cap", 1))})
    for cid in COSMETIC_ORDER:
        var c: Dictionary = get_cosmetic(str(cid))
        out.append({"sku": "cos:" + str(cid), "category": "cosmetics", "kind": "cosmetic", "ref": str(cid),
            "name": str(c.get("name", cid)), "price": int(c.get("price", 60)), "desc": str(c.get("desc", "")),
            "art": str(c.get("art", "")), "once": true, "slot": str(c.get("slot", "title")), "color": str(c.get("color", "#d9d2bd"))})
    for did in DECOR_ORDER:
        var d: Dictionary = get_decor(str(did))
        out.append({"sku": "decor:" + str(did), "category": "decor", "kind": "decor", "ref": str(did),
            "name": str(d.get("name", did)), "price": int(d.get("price", 70)), "desc": str(d.get("desc", "")),
            "art": str(d.get("art", "")), "once": true})
    return out


static func shop_item(sku: String) -> Dictionary:
    for raw in shop_items():
        var it: Dictionary = raw as Dictionary
        if str(it.get("sku", "")) == sku:
            return it
    return {}


static func slot_name(slot: String) -> String:
    return str(SLOT_NAMES.get(slot, slot))


static func cosmetic_slot_name(slot: String) -> String:
    return str(COSMETIC_SLOT_NAMES.get(slot, slot))
