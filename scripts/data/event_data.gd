extends RefCounted
class_name EventData

## v1.1 江湖万象 · 随机事件目录（纯数据 + 纯静态查询，无场景树 / autoload 依赖）。
## 本文件由 scripts/autoload/events.gd 读取；执行逻辑（发奖 / 扣罚 / 弹窗 / 战斗接线）在 Events。
## 契约必含字段（每条事件）：id, type, level, context, title, dialogue[], choices[]。
##   level   : 事件等级 1..5 星（EventDialog 显示；对战事件同时是奖励档位）
##   context : "hall" 大厅 / "battle" 战斗援助与敌方援手 / "trial" 秘境试炼 / "alchemy" 炼药后
##   dialogue: [{who: "narrator"|"npc"|"you", text: String}, ...]
##   choices : [{text, hint?, action?, ...}]，action 由 Events._resolve_choice 解释
## 额外字段：npc{name,title,portrait,face?,portrait_fallback?}、weight、min_level、requires_flag、
##           once_flag、enemy_id、trial_id、trial_key、helper{...}、ally{...}
## 字段语义、奖罚公式、flags 彩蛋与 force QA 见 docs/EVENT_SYSTEM.md。

const CONTEXT_HALL: String = "hall"
const CONTEXT_BATTLE: String = "battle"
const CONTEXT_TRIAL: String = "trial"
const CONTEXT_ALCHEMY: String = "alchemy"
const CONTEXTS: Array = ["hall", "battle", "trial", "alchemy"]
const LEVEL_STARS_MAX: int = 5
const TRIAL_IDS: Array = ["trial_qingluo", "trial_chiyan", "trial_xuanbing", "trial_xingyun", "trial_taixu"]

const CONTEXT_LABELS: Dictionary = {
    "hall": "落雁镇 · 江湖偶遇",
    "battle": "战中 · 意外来客",
    "trial": "秘境 · 试炼奇遇",
    "alchemy": "丹房 · 炉边小记"
}

const TYPE_LABELS: Dictionary = {
    "duel": "江湖战书",
    "help": "仗义求助",
    "beggar": "街头乞者",
    "story": "江湖见闻",
    "helper": "仗义援手",
    "scam": "包藏祸心",
    "ally": "敌方援手",
    "trial": "试炼奇遇",
    "alchemy": "丹房小记"
}

const EVENTS: Array = [
    {
        "id": "hall_duel_1",
        "type": "duel",
        "level": 1,
        "context": "hall",
        "title": "斗笠刀客 · 下战书",
        "enemy_id": "duel_1",
        "weight": 1.2,
        "npc": {"name": "斗笠刀客", "title": "江湖挑战者 · 下战书", "portrait": "res://assets/art/enemies/e1_portrait.png", "face": "res://assets/art/enemies/e1_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "落雁镇口，一名斗笠压得极低的刀客横刀而立，拦住了你的去路。"},
            {"who": "npc", "text": "听说你最近风头正盛？敢不敢接我一刀？"},
            {"who": "you", "text": "阁下是谁？"},
            {"who": "npc", "text": "江湖上混口饭吃，谁的名号响亮，总得有人来掂一掂分量。接，还是不接？"}
        ],
        "choices": [
            {"text": "接下战书，放手一战", "hint": "掷骰定先手 · 胜得机缘 4、银两 20、修为 22 及药材矿物；败则折机缘与资源", "action": "duel_accept"},
            {"text": "婉言推辞，转身离去", "hint": "机缘 -1，并失去一份随机资源", "action": "duel_decline"}
        ]
    },
    {
        "id": "hall_duel_2",
        "type": "duel",
        "level": 2,
        "context": "hall",
        "title": "青衣剑客 · 问剑",
        "enemy_id": "duel_2",
        "weight": 1,
        "min_level": 2,
        "npc": {"name": "青衣剑客", "title": "江湖挑战者 · 问剑", "portrait": "res://assets/art/enemies/e4_portrait.png", "face": "res://assets/art/enemies/e4_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "茶肆外的青石道上，一位青衣剑客抱剑而立。见你走来，他微微颔首。"},
            {"who": "npc", "text": "剑不必快，心静则灵。在下云游至此，见你身上有剑意，便想讨教一式。"},
            {"who": "you", "text": "你我素不相识，何必动剑？"},
            {"who": "npc", "text": "点到为止，不负侠名。若你胜了，这一囊盘缠便归你。请。"}
        ],
        "choices": [
            {"text": "还剑一礼，接下这一战", "hint": "掷骰定先手 · 胜得机缘 6、银两 26、修为 30 及药材矿物；败则折机缘与资源", "action": "duel_accept"},
            {"text": "抱拳推辞", "hint": "机缘 -1，并失去一份随机资源", "action": "duel_decline"}
        ]
    },
    {
        "id": "hall_duel_3",
        "type": "duel",
        "level": 3,
        "context": "hall",
        "title": "铁掌武师 · 铁掌开碑",
        "enemy_id": "duel_3",
        "weight": 0.9,
        "min_level": 3,
        "npc": {"name": "铁掌武师", "title": "江湖挑战者 · 铁掌", "portrait": "res://assets/art/enemies/e3_portrait.png", "face": "res://assets/art/enemies/e3_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "演武场边，一个铁塔般的汉子把双掌往石墩上一拍，石屑簌簌而落。"},
            {"who": "npc", "text": "听说你近来连胜数场？拳头硬不硬，试过才知道。"},
            {"who": "you", "text": "我与阁下无冤无仇……"},
            {"who": "npc", "text": "少废话！铁掌帮的规矩：想从这条道过，先接我三掌！"}
        ],
        "choices": [
            {"text": "沉肩扎马，接下这一战", "hint": "掷骰定先手 · 胜得机缘 8、银两 32、修为 38 及药材矿物；败则折机缘与资源", "action": "duel_accept"},
            {"text": "自认不敌，拱手退去", "hint": "机缘 -1，并失去一份随机资源", "action": "duel_decline"}
        ]
    },
    {
        "id": "hall_duel_4",
        "type": "duel",
        "level": 4,
        "context": "hall",
        "title": "血衣刺客 · 索命",
        "enemy_id": "duel_4",
        "weight": 0.8,
        "min_level": 5,
        "npc": {"name": "血衣刺客", "title": "江湖挑战者 · 索命", "portrait": "res://assets/art/enemies/e5_portrait.png", "face": "res://assets/art/enemies/e5_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "夜色如墨，一道血衣身影无声无息地挡在了巷口。"},
            {"who": "npc", "text": "有人出价买你的命。接招吧。"},
            {"who": "you", "text": "是谁？"},
            {"who": "npc", "text": "血衣楼的规矩——只认赏金，不认人。"}
        ],
        "choices": [
            {"text": "既然如此，唯有一战", "hint": "掷骰定先手 · 胜得机缘 10、银两 38、修为 46 及药材矿物；败则折机缘与资源", "action": "duel_accept"},
            {"text": "破窗而逃", "hint": "机缘 -1，并失去一份随机资源", "action": "duel_decline"}
        ]
    },
    {
        "id": "hall_help_herb",
        "type": "help",
        "level": 1,
        "context": "hall",
        "title": "回春堂的急单",
        "weight": 1.4,
        "npc": {"name": "陈掌柜", "title": "回春堂 · 掌柜", "portrait": "res://assets/art/enemies/e4_portrait.png", "face": "res://assets/art/enemies/e4_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "回春堂门前排起了长队。掌柜掀帘出来，一眼瞧见了你。"},
            {"who": "npc", "text": "少侠来得正好！镇上时疫又起，我这儿药材告急。"},
            {"who": "npc", "text": "你手中若有富余的药材，我愿出双倍价钱收下，也算为落雁镇尽一份心。"},
            {"who": "you", "text": "（看了看自己的行囊）"}
        ],
        "choices": [
            {"text": "把富余的药材卖给他", "action": "help_sell", "kinds": ["ingredient"], "hint": "按市价两倍收 · 机缘 +2"},
            {"text": "摇头婉拒", "action": "help_decline", "hint": "机缘 -1，并失去一份随机资源"}
        ]
    },
    {
        "id": "hall_help_equip",
        "type": "help",
        "level": 2,
        "context": "hall",
        "title": "铁匠铺的托付",
        "weight": 1.2,
        "npc": {"name": "老铁匠", "title": "落雁铁匠铺 · 掌柜", "portrait": "res://assets/art/enemies/e3_portrait.png", "face": "res://assets/art/enemies/e3_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "叮叮当当的锤声里，老铁匠抬起头来，抹了把额上的汗。"},
            {"who": "npc", "text": "少侠，铺里正重铸一件旧甲，还差一件趁手的旧兵刃来引火。"},
            {"who": "npc", "text": "你若有闲置的装备，老头子愿出好价钱收下——留它在箱底蒙尘，不如换些盘缠。"},
            {"who": "you", "text": "（想起行囊里的几件旧物）"}
        ],
        "choices": [
            {"text": "挑一件闲置的装备卖给他", "action": "help_sell", "kinds": ["equipment"], "hint": "按市价一倍半收 · 机缘 +2"},
            {"text": "摇头婉拒", "action": "help_decline", "hint": "机缘 -1，并失去一份随机资源"}
        ]
    },
    {
        "id": "hall_help_mineral",
        "type": "help",
        "level": 2,
        "context": "hall",
        "title": "铸剑师的寻矿启事",
        "weight": 1.2,
        "npc": {"name": "莫问", "title": "游方铸剑师", "portrait": "res://assets/art/enemies/e4_portrait.png", "face": "res://assets/art/enemies/e4_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "镇口告示牌前围了几个人。一名背剑的铸剑师正对着一张寻矿启事出神。"},
            {"who": "npc", "text": "好剑须好矿。我寻遍名山，只差几味矿材便可开炉。"},
            {"who": "npc", "text": "这位少侠若肯割爱，我出双倍市价收你手中的矿材，绝不叫你吃亏。"}
        ],
        "choices": [
            {"text": "把矿材卖给他", "action": "help_sell", "kinds": ["mineral"], "hint": "按市价两倍收 · 机缘 +2"},
            {"text": "摇头婉拒", "action": "help_decline", "hint": "机缘 -1，并失去一份随机资源"}
        ]
    },
    {
        "id": "hall_beggar_1",
        "type": "beggar",
        "level": 1,
        "context": "hall",
        "title": "雪中老乞",
        "weight": 1.3,
        "npc": {"name": "雪中老丐", "title": "落雁镇口 · 乞者", "portrait": "res://assets/art/enemies/e1_portrait.png", "face": "res://assets/art/enemies/e1_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "暮雪纷纷，镇口墙根下缩着一个老乞丐。破碗里落了几片雪，不见一文钱。"},
            {"who": "npc", "text": "行行好吧……老汉三日没沾米水了……"},
            {"who": "you", "text": "（手探向钱袋）"}
        ],
        "choices": [
            {
                "text": "施舍 5 两银子",
                "action": "generic",
                "cost": {"coins": 5},
                "give": {"fate": 3},
                "set_flag": "beggar_kindness",
                "hint": "银两 -5 · 机缘 +3",
                "lines": ["老丐颤巍巍地接过银子，向你深深一揖。", "「好人自有好报……」"]
            },
            {"text": "分他半块干粮", "action": "generic", "give": {"fate": 2}, "set_flag": "beggar_kindness", "hint": "机缘 +2", "lines": ["你把怀里的半块干粮掰给他。老丐连声道谢，眉眼舒展开来。"]},
            {"text": "掩鼻绕开", "action": "decline", "hint": "机缘 -1，并失去一份随机资源"}
        ]
    },
    {
        "id": "hall_beggar_2",
        "type": "beggar",
        "level": 1,
        "context": "hall",
        "title": "卖艺的小乞儿",
        "weight": 1.1,
        "npc": {"name": "小乞儿", "title": "抱琵琶的卖艺女童", "portrait": "res://assets/art/enemies/e2_portrait.png", "face": "res://assets/art/enemies/e2_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "街角传来几声不成调的琵琶。一个抱着破琵琶的小女孩缩在檐下，面前的空碗被风吹得打转。"},
            {"who": "npc", "text": "客官……听一支曲儿吧。我娘病了，我想换几个铜板抓药。"},
            {"who": "you", "text": "（她的指节冻得通红）"}
        ],
        "choices": [
            {
                "text": "给她 3 两银子",
                "action": "generic",
                "cost": {"coins": 3},
                "give": {"fate": 2},
                "set_flag": "beggar_kindness",
                "hint": "银两 -3 · 机缘 +2",
                "lines": ["小乞儿眼睛一亮，抱着琵琶给你磕了个头。", "「我给您弹一支最好听的！」"]
            },
            {"text": "教她一招护身的把式", "action": "generic", "give": {"fate": 2}, "set_flag": "beggar_kindness", "hint": "机缘 +2", "lines": ["你比划了几式最简单的架势。小乞儿学得认真，眸子里有了光。"]},
            {"text": "叹气走开", "action": "decline", "hint": "机缘 -1，并失去一份随机资源"}
        ]
    },
    {
        "id": "hall_story_1",
        "type": "story",
        "level": 1,
        "context": "hall",
        "title": "听雨楼的说书人",
        "weight": 1.5,
        "once_flag": "story_teahouse",
        "npc": {"name": "柳三变", "title": "听雨楼 · 说书先生", "portrait": "res://assets/art/enemies/e4_portrait.png", "face": "res://assets/art/enemies/e4_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "听雨楼里醒木一拍，满堂俱静。说书先生捻着山羊须，讲起一桩旧事。"},
            {"who": "npc", "text": "四十年前，镇西古井夜夜剑鸣，有人说是太虚古墟的剑灵在寻人。"},
            {"who": "npc", "text": "那剑灵守着一句誓言，等的人却不是他……诸位若不信，月圆之夜去井边听听。"},
            {"who": "you", "text": "（剑鸣……古井……）"}
        ],
        "choices": [
            {
                "text": "打赏 2 两，请先生细说",
                "action": "generic",
                "cost": {"coins": 2},
                "give": {"fate": 2},
                "set_flag": "story_teahouse",
                "hint": "银两 -2 · 机缘 +2 · 记下一段传说",
                "lines": ["先生收了赏银，压低声音：镇西古井边上，有半首诗。", "「月照寒潭千尺深，一念归处是无名。」"]
            },
            {"text": "把这段话记在心里", "action": "generic", "give": {"fate": 1}, "set_flag": "story_teahouse", "hint": "机缘 +1 · 记下一段传说", "lines": ["你默默记下「镇西古井」四个字，转身上了街。"]},
            {"text": "江湖传闻，听过便罢", "action": "generic", "hint": "不记这段传闻", "lines": ["你笑着摇摇头，起身出了茶楼。"]}
        ]
    },
    {
        "id": "hall_story_2",
        "type": "story",
        "level": 1,
        "context": "hall",
        "title": "镇西古井",
        "weight": 3,
        "requires_flag": "story_teahouse",
        "once_flag": "story_well",
        "npc": {"name": "井中剑影", "title": "镇西古井 · 剑鸣", "portrait": "res://assets/art/enemies/beast_5_portrait.png", "portrait_fallback": "res://assets/art/enemies/e6_portrait.png"},
        "dialogue": [
            {"who": "narrator", "text": "月上中天，你循着说书人的话来到镇西古井。荒草没膝，井口却干净得没有一丝苔痕。"},
            {"who": "narrator", "text": "俯身望去，井水幽深如墨。一缕细若游丝的剑鸣，自井底缓缓升起。"},
            {"who": "npc", "text": "……来者，可是听了那半首诗？"},
            {"who": "you", "text": "井里有人？"},
            {"who": "npc", "text": "下来的路只有一条。带着剑意，或者带着一颗不惧的心。"}
        ],
        "choices": [
            {
                "text": "顺着井壁攀援而下",
                "action": "generic",
                "give": {"fate": 3},
                "set_flag": "story_well",
                "hint": "机缘 +3 · 下到井底",
                "lines": ["井壁湿滑，你一步步攀下十余丈，终于落到井底。", "脚下有半截锈剑，剑身上的刻字已模糊不清。"]
            },
            {"text": "对着井口，拜了三拜", "action": "generic", "give": {"fate": 2}, "set_flag": "story_well", "hint": "机缘 +2 · 以示敬意", "lines": ["你朝井口郑重拜了三拜。剑鸣悠悠，似在应答。"]}
        ]
    },
    {
        "id": "hall_story_3",
        "type": "story",
        "level": 2,
        "context": "hall",
        "title": "井底剑灵",
        "weight": 4,
        "requires_flag": "story_well",
        "once_flag": "story_sword",
        "npc": {"name": "太虚剑灵", "title": "镇西古井 · 一缕残念", "portrait": "res://assets/art/enemies/e6_portrait.png", "face": "res://assets/art/enemies/e6_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "井底无光，你却看得见——一个透明的身影立在锈剑旁，衣袂无风自动。"},
            {"who": "npc", "text": "四十年前，太虚古墟崩毁，我携一缕剑意逃出，在此等人。"},
            {"who": "npc", "text": "等的人没有来。可你来了，又听了那半首诗。"},
            {"who": "you", "text": "那半首诗，后半句是什么？"},
            {"who": "npc", "text": "「月照寒潭千尺深，一念归处是无名。」记住它。江湖之上，莫要忘了自己为何拔剑。"}
        ],
        "choices": [
            {
                "text": "接住那一缕剑意",
                "action": "generic",
                "give": {"fate": 5},
                "set_flag": "story_sword",
                "hint": "机缘 +5 · 得剑灵馈赠",
                "lines": ["一缕清凉的剑意没入眉心。锈剑应声而碎，化作了齑粉。", "剑灵含笑而散。你忽然明白了说书人没说完的那句话。"]
            },
            {
                "text": "问它：等的人是谁？",
                "action": "generic",
                "give": {"fate": 4},
                "set_flag": "story_sword",
                "hint": "机缘 +4 · 听完这段旧事",
                "lines": ["「一个……再也来不了的人。」剑灵的声音渐渐低了下去。", "你朝空荡荡的井底一揖，转身攀上井口。"]
            }
        ]
    },
    {
        "id": "hall_story_4",
        "type": "story",
        "level": 1,
        "context": "hall",
        "title": "老丐的谢礼",
        "weight": 3,
        "requires_flag": "beggar_kindness",
        "once_flag": "beggar_gift",
        "npc": {"name": "雪中老丐", "title": "落雁镇口 · 乞者", "portrait": "res://assets/art/enemies/e1_portrait.png", "face": "res://assets/art/enemies/e1_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "才转过街角，一个熟悉的身影从墙根后闪出，拦在你面前。"},
            {"who": "npc", "text": "少侠留步。老汉虽穷，却也知道有恩必报。"},
            {"who": "npc", "text": "这个你拿着——它在我怀里揣了三十年，兴许比银子值钱。"},
            {"who": "you", "text": "（那是一枚磨得发亮的旧铜钱，边缘刻着细密的纹路）"}
        ],
        "choices": [
            {"text": "收下这份心意", "action": "generic", "give": {"fate": 3, "coins": 8}, "set_flag": "beggar_gift", "hint": "机缘 +3 · 银两 +8", "lines": ["铜钱入手微温。你隐约觉得，这枚钱币今后或许还会有用处。"]},
            {"text": "把铜钱还给他，只求他平安", "action": "generic", "give": {"fate": 2}, "set_flag": "beggar_gift", "hint": "机缘 +2", "lines": ["老丐愣了愣，咧嘴笑了。他把铜钱塞回怀里，转身哼着不知名的小调走了。"]}
        ]
    },
    {
        "id": "hall_story_5",
        "type": "story",
        "level": 1,
        "context": "hall",
        "title": "老槐树下的无字碑",
        "weight": 1,
        "once_flag": "story_tree",
        "npc": {"name": "守碑人", "title": "落雁镇东 · 老槐树下", "portrait": "res://assets/art/heroes/qing_portrait.png", "face": "res://assets/art/heroes/qing_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "镇东老槐树下立着一块无字碑。碑面覆满青苔，不知何年何月所立。"},
            {"who": "npc", "text": "你也来看这块碑？老汉守了它四十年，从没见上面有过字。"},
            {"who": "npc", "text": "昨天夜里下雨，苔藓褪去了一层——你瞧。"},
            {"who": "you", "text": "（碑上隐约浮现出四个字：侠者无名）"}
        ],
        "choices": [
            {"text": "以指为笔，在碑旁添一句", "action": "generic", "give": {"fate": 2}, "set_flag": "story_tree", "hint": "机缘 +2", "lines": ["你以指为笔，在碑隙间划下：「但求无愧」。青苔很快便合拢了。"]},
            {"text": "掬土掩回青苔，不扰前人", "action": "generic", "give": {"fate": 1}, "set_flag": "story_tree", "hint": "机缘 +1", "lines": ["你把土轻轻覆回去。风过老槐，满树叶子沙沙作响。"]}
        ]
    },
    {
        "id": "battle_helper_1",
        "type": "helper",
        "level": 1,
        "context": "battle",
        "title": "白衣剑客 · 仗义援手",
        "npc": {"name": "白衣剑客", "title": "路见不平的游侠", "portrait": "res://assets/art/enemies/e4_portrait.png", "face": "res://assets/art/enemies/e4_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "一道白影自林间掠出，落在你身侧。来者青衫似雪，长剑尚未出鞘。"},
            {"who": "npc", "text": "阁下以寡敌众，未免不公。在下不才，愿助一臂之力。"},
            {"who": "you", "text": "萍水相逢，阁下为何帮我？"},
            {"who": "npc", "text": "路见不平而已。事后不必言谢，请！"}
        ],
        "helper": {"name": "白衣剑客", "level": 1, "attack": 5, "scam": false, "share": 0, "kind": "swordsman"},
        "choices": [
            {"text": "请白衣剑客相助", "action": "battle_helper_accept", "hint": "此后你每次结束回合时，他先出手助战"},
            {"text": "好意心领，我自应付", "action": "battle_helper_decline", "hint": "不领援助，独自应战"}
        ]
    },
    {
        "id": "battle_helper_2",
        "type": "helper",
        "level": 2,
        "context": "battle",
        "title": "独臂老剑客 · 木剑相助",
        "npc": {"name": "独臂老剑客", "title": "隐居多年的前辈", "portrait": "res://assets/art/enemies/e1_portrait.png", "face": "res://assets/art/enemies/e1_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "一位独臂老者拄着木剑从坡上踱下，袖管空荡荡的，眼神却亮得惊人。"},
            {"who": "npc", "text": "左手剑，一样能斩人。年轻人，我瞧你顺眼，来搭把手。"},
            {"who": "you", "text": "前辈的左手……"},
            {"who": "npc", "text": "旧事不必提。看好了，这一剑我只用三成力。"}
        ],
        "helper": {"name": "独臂老剑客", "level": 2, "attack": 7, "scam": false, "share": 0, "kind": "old_swordsman"},
        "choices": [
            {"text": "请老剑客出手相助", "action": "battle_helper_accept", "hint": "此后你每次结束回合时，他先出手助战"},
            {"text": "不敢劳烦前辈", "action": "battle_helper_decline", "hint": "不领援助，独自应战"}
        ]
    },
    {
        "id": "battle_helper_3",
        "type": "helper",
        "level": 1,
        "context": "battle",
        "title": "青萝药童 · 药粉助阵",
        "npc": {"name": "青萝药童", "title": "背着药篓的小童", "portrait": "res://assets/art/enemies/e2_portrait.png", "face": "res://assets/art/enemies/e2_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "一个背着药篓的小童从树后探出脑袋，腮帮子鼓鼓的。"},
            {"who": "npc", "text": "我、我这里有能让人睁不开眼的药粉！我帮你撒他！"},
            {"who": "you", "text": "你小小年纪，不怕吗？"},
            {"who": "npc", "text": "师父说，路见不平要拔刀……我没有刀，有药粉！"}
        ],
        "helper": {"name": "青萝药童", "level": 1, "attack": 4, "scam": false, "share": 0, "kind": "herb_boy"},
        "choices": [
            {"text": "让药童撒药助阵", "action": "battle_helper_accept", "hint": "此后你每次结束回合时，他先出手助战"},
            {"text": "摸摸他的头，让他躲远些", "action": "battle_helper_decline", "hint": "不领援助，独自应战"}
        ]
    },
    {
        "id": "battle_helper_4",
        "type": "helper",
        "level": 3,
        "context": "battle",
        "title": "慈航师太 · 拂尘援手",
        "npc": {"name": "慈航师太", "title": "云游四方的比丘尼", "portrait": "res://assets/art/heroes/qing_portrait.png", "face": "res://assets/art/heroes/qing_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "一声清磬响过，一位手持拂尘的师太缓步而来，衣袂不染尘埃。"},
            {"who": "npc", "text": "施主身陷恶战，贫尼既逢此缘，便助你一回。"},
            {"who": "you", "text": "多谢师太。只是刀剑无眼……"},
            {"who": "npc", "text": "无妨。拂尘扫处，自会替你挡下几分杀气。"}
        ],
        "helper": {"name": "慈航师太", "level": 3, "attack": 10, "scam": false, "share": 0, "kind": "nun"},
        "choices": [
            {"text": "合十称谢，请师太相助", "action": "battle_helper_accept", "hint": "此后你每次结束回合时，她先出手助战"},
            {"text": "不愿连累师太，婉言相谢", "action": "battle_helper_decline", "hint": "不领援助，独自应战"}
        ]
    },
    {
        "id": "battle_scam_1",
        "type": "scam",
        "level": 2,
        "context": "battle",
        "title": "笑面道人 · 黄雀在后",
        "npc": {"name": "笑面道人", "title": "自称云游散修", "portrait": "res://assets/art/enemies/e4_portrait.png", "face": "res://assets/art/enemies/e4_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "一名笑面道人摇着拂尘踱来，眯眼打量着你与对手。"},
            {"who": "npc", "text": "无量天尊。贫道观少侠印堂发亮，今日必有贵人相助——说的便是贫道。"},
            {"who": "you", "text": "……道长有何指教？"},
            {"who": "npc", "text": "贫道愿助少侠一臂之力。只是事后嘛，须分润些香火钱，嘿嘿。"}
        ],
        "helper": {"name": "笑面道人", "level": 2, "attack": 8, "scam": true, "share": 0.25, "kind": "smiling_daoist"},
        "choices": [
            {"text": "让笑面道人出手相助", "action": "battle_helper_accept", "hint": "他自称每回合可助你数点伤害 · 事后要分香火钱"},
            {"text": "谢绝道长的「好意」", "action": "battle_helper_decline", "hint": "不领援助，独自应战"}
        ]
    },
    {
        "id": "battle_scam_2",
        "type": "scam",
        "level": 1,
        "context": "battle",
        "title": "「剑仙」赵半仙 · 虚张声势",
        "npc": {"name": "「剑仙」赵半仙", "title": "街头卖艺的「高人」", "portrait": "res://assets/art/enemies/e1_portrait.png", "face": "res://assets/art/enemies/e1_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "街角窜出一个背木剑的汉子，冲你挤眉弄眼。"},
            {"who": "npc", "text": "少侠！贫道赵半仙，行走江湖三十年，一剑曾挡百万师！今日有缘，愿助你一臂之力！"},
            {"who": "you", "text": "你……真的会剑？"},
            {"who": "npc", "text": "这个嘛，招式不重要，气势要到！"}
        ],
        "helper": {"name": "「剑仙」赵半仙", "level": 1, "attack": 6, "scam": true, "share": 0.2, "kind": "zhao_banxian"},
        "choices": [
            {"text": "姑且信他一回", "action": "battle_helper_accept", "hint": "他自称每回合可助你数点伤害 · 看上去不太靠谱"},
            {"text": "摆手让他走开", "action": "battle_helper_decline", "hint": "不领援助，独自应战"}
        ]
    },
    {
        "id": "battle_scam_3",
        "type": "scam",
        "level": 2,
        "context": "battle",
        "title": "双面说客 · 口蜜腹剑",
        "npc": {"name": "双面说客", "title": "笑里藏刀的和事佬", "portrait": "res://assets/art/enemies/e5_portrait.png", "face": "res://assets/art/enemies/e5_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "一个满脸堆笑的说客凑了上来，一手搭上你的肩，一手不知往哪藏。"},
            {"who": "npc", "text": "哎呀呀，这位兄台何必动怒？小的最会劝架了。我来帮你，保准让你赢得漂亮！"},
            {"who": "you", "text": "你到底是哪一边的？"},
            {"who": "npc", "text": "自然是……站在赢的那一边。嘿嘿。"}
        ],
        "helper": {"name": "双面说客", "level": 2, "attack": 7, "scam": true, "share": 0.3, "kind": "two_faced"},
        "choices": [
            {"text": "让他「帮」你一把", "action": "battle_helper_accept", "hint": "他自称每回合可助你数点伤害 · 来意不明"},
            {"text": "推开他，自己来", "action": "battle_helper_decline", "hint": "不领援助，独自应战"}
        ]
    },
    {
        "id": "battle_ally_1",
        "type": "ally",
        "level": 1,
        "context": "battle",
        "title": "山匪同伙 · 以一敌二",
        "npc": {"name": "山匪同伙", "title": "从山道旁钻出的汉子", "portrait": "res://assets/art/enemies/e1_portrait.png", "face": "res://assets/art/enemies/e1_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "山道旁又钻出一道身影，手里掂着刀，冲你的对手咧嘴一笑。"},
            {"who": "npc", "text": "老大，我来助你！"},
            {"who": "you", "text": "……看来今日是躲不过这场恶战了。"}
        ],
        "ally": {"name": "山匪同伙", "hp": 14, "max_hp": 14, "attack": 4},
        "choices": [
            {"text": "以一敌二，又有何惧！", "action": "battle_ally_accept", "hint": "敌方将多一名援手"},
            {"text": "抛下 5 两银子，请他袖手旁观", "action": "battle_ally_avoid", "cost": {"coins": 5}, "hint": "银两 -5 · 敌方不增援手"},
            {"text": "以 2 点机缘化去这段因果", "action": "battle_ally_avoid", "cost": {"fate": 2}, "hint": "机缘 -2 · 敌方不增援手"}
        ]
    },
    {
        "id": "battle_ally_2",
        "type": "ally",
        "level": 2,
        "context": "battle",
        "title": "驯狼人 · 苍狼啸野",
        "npc": {"name": "驯狼人", "title": "吹着骨哨的猎人", "portrait": "res://assets/art/enemies/e3_portrait.png", "face": "res://assets/art/enemies/e3_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "林间传来一声悠长的骨哨。草木分开，一头灰狼悄无声息地踱了出来。"},
            {"who": "npc", "text": "去，帮我把这家伙的腿咬断！"},
            {"who": "you", "text": "连畜生也来凑热闹……"}
        ],
        "ally": {"name": "苍狼", "hp": 12, "max_hp": 12, "attack": 4},
        "choices": [
            {"text": "迎战驯狼人与苍狼", "action": "battle_ally_accept", "hint": "敌方将多一名援手"},
            {"text": "抛下 6 两银子，请他吹哨唤回苍狼", "action": "battle_ally_avoid", "cost": {"coins": 6}, "hint": "银两 -6 · 敌方不增援手"},
            {"text": "以 2 点机缘化去这段因果", "action": "battle_ally_avoid", "cost": {"fate": 2}, "hint": "机缘 -2 · 敌方不增援手"}
        ]
    },
    {
        "id": "battle_ally_3",
        "type": "ally",
        "level": 2,
        "context": "battle",
        "title": "五毒童子 · 毒蛛噬心",
        "npc": {"name": "五毒童子", "title": "腰间挂满竹筒的童子", "portrait": "res://assets/art/enemies/e2_portrait.png", "face": "res://assets/art/enemies/e2_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "一阵细碎的沙沙声顺着地面爬来。一个童子蹲在墙头，手里把玩着竹筒。"},
            {"who": "npc", "text": "嘻嘻，我这只小花蛛饿了好几天啦，正好拿你们喂它。"},
            {"who": "you", "text": "……小心，有东西爬出来了。"}
        ],
        "ally": {"name": "毒蛛", "hp": 16, "max_hp": 16, "attack": 5},
        "choices": [
            {"text": "迎战五毒童子与毒蛛", "action": "battle_ally_accept", "hint": "敌方将多一名援手"},
            {"text": "抛下 8 两银子，请童子换个地方喂蛛", "action": "battle_ally_avoid", "cost": {"coins": 8}, "hint": "银两 -8 · 敌方不增援手"},
            {"text": "以 3 点机缘化去这段因果", "action": "battle_ally_avoid", "cost": {"fate": 3}, "hint": "机缘 -3 · 敌方不增援手"}
        ]
    },
    {
        "id": "battle_ally_4",
        "type": "ally",
        "level": 3,
        "context": "battle",
        "title": "铁掌帮众 · 群殴之约",
        "npc": {"name": "铁掌帮众", "title": "闻讯赶来的铁掌帮弟子", "portrait": "res://assets/art/enemies/e3_portrait.png", "face": "res://assets/art/enemies/e3_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "沉重的脚步声由远及近。一名铁掌帮弟子捋着袖子赶来，在对手身旁站定。"},
            {"who": "npc", "text": "师兄，我来迟了！这小子让我来收拾！"},
            {"who": "you", "text": "今天这是什么日子……"}
        ],
        "ally": {"name": "铁掌帮众", "hp": 18, "max_hp": 18, "attack": 5},
        "choices": [
            {"text": "迎战铁掌帮众", "action": "battle_ally_accept", "hint": "敌方将多一名援手"},
            {"text": "抛下 10 两银子，请他去喝碗茶", "action": "battle_ally_avoid", "cost": {"coins": 10}, "hint": "银两 -10 · 敌方不增援手"},
            {"text": "以 3 点机缘化去这段因果", "action": "battle_ally_avoid", "cost": {"fate": 3}, "hint": "机缘 -3 · 敌方不增援手"}
        ]
    },
    {
        "id": "trial_qingluo_spring",
        "type": "trial",
        "level": 1,
        "context": "trial",
        "title": "灵泉映月",
        "trial_id": "trial_qingluo",
        "trial_key": "qingluo",
        "npc": {"name": "青萝采药女", "title": "灵谷 · 采药人", "portrait": "res://assets/art/heroes/su_portrait.png", "face": "res://assets/art/heroes/su_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "转过一道藤桥，一泓灵泉映着月影，水面上浮着一层薄薄的灵气。"},
            {"who": "npc", "text": "嘘——别惊了泉眼。这水只在月圆后三夜才这样清。"},
            {"who": "npc", "text": "渴了便饮一口；若想带些走，就要看你的造化了。"}
        ],
        "choices": [
            {"text": "掬一捧泉水饮下", "action": "generic", "give": {"fate": 4}, "hint": "机缘 +4", "lines": ["泉水入喉，一股清凉直透百脉。你只觉心神澄澈，感悟良多。"]},
            {"text": "采下泉边的灵草", "action": "generic", "give": {"ingredients": {"chilingzhi": 1, "hantanlian": 1}}, "hint": "赤灵芝 ×1 · 寒潭莲 ×1", "lines": ["泉边两株灵草沾着露水，被你小心收入囊中。"]},
            {"text": "装一壶泉水，留待归途", "action": "generic", "give": {"fate": 2, "coins": 8}, "hint": "机缘 +2 · 银两 +8", "lines": ["你把泉水装进水囊。路上渴时饮一口，精神大振。"]}
        ]
    },
    {
        "id": "trial_qingluo_deer",
        "type": "trial",
        "level": 1,
        "context": "trial",
        "title": "鹿灵引路",
        "trial_id": "trial_qingluo",
        "trial_key": "qingluo",
        "npc": {"name": "青萝鹿灵", "title": "灵谷 · 月华所生", "portrait": "res://assets/art/enemies/beast_1_portrait.png", "portrait_fallback": "res://assets/art/enemies/e2_portrait.png"},
        "dialogue": [
            {"who": "narrator", "text": "林间雾气忽散，一头通体生光的鹿灵立在青石上，回眸望你。"},
            {"who": "npc", "text": "呦——"},
            {"who": "narrator", "text": "鹿灵轻鸣一声，转身向谷深处行了几步，又停下来看你。"},
            {"who": "you", "text": "（它似乎想带路）"}
        ],
        "choices": [
            {"text": "跟随鹿灵深入", "action": "generic", "give": {"fate": 5}, "hint": "机缘 +5", "lines": ["鹿灵领你穿过一片藤萝，来到一处隐蔽的药圃。药香扑面，你只觉灵台清明。"]},
            {"text": "向鹿灵一揖，原路返回", "action": "generic", "give": {"fate": 2, "coins": 6}, "hint": "机缘 +2 · 银两 +6", "lines": ["你朝鹿灵郑重一揖。它歪了歪头，化作一缕青光没入林中。"]}
        ]
    },
    {
        "id": "trial_qingluo_vine",
        "type": "trial",
        "level": 1,
        "context": "trial",
        "title": "藤蔓间的呼救",
        "trial_id": "trial_qingluo",
        "trial_key": "qingluo",
        "npc": {"name": "采药老翁", "title": "被藤蔓缠住的采药人", "portrait": "res://assets/art/enemies/e3_portrait.png", "face": "res://assets/art/enemies/e3_face.png"},
        "dialogue": [{"who": "narrator", "text": "谷中藤蔓忽然簌簌作响。循声望去，一个背着药篓的老翁被垂藤缠住了脚踝，倒吊在半空。"}, {"who": "npc", "text": "少侠！救命——这鬼藤越发缠得紧了！"}],
        "choices": [
            {"text": "挥剑斩断藤蔓", "action": "generic", "give": {"fate": 3, "coins": 8}, "hint": "机缘 +3 · 银两 +8", "lines": ["藤蔓应声而断。老翁落地，千恩万谢地塞给你一包碎银。"]},
            {"text": "以掌力震开藤蔓", "action": "generic", "give": {"fate": 3, "ingredients": {"xuejiecao": 1}}, "hint": "机缘 +3 · 血竭草 ×1", "lines": ["你运掌一震，藤蔓松动滑落。老翁从药篓里摸出一株血竭草相赠。"]},
            {"text": "绕道而行，只当没听见", "action": "decline", "hint": "机缘 -1，并失去一份随机资源"}
        ]
    },
    {
        "id": "trial_chiyan_forge",
        "type": "trial",
        "level": 2,
        "context": "trial",
        "title": "熔火古炉",
        "trial_id": "trial_chiyan",
        "trial_key": "chiyan",
        "npc": {"name": "赤焰炉灵", "title": "熔窟深处 · 古炉残魂", "portrait": "res://assets/art/enemies/e6_portrait.png", "face": "res://assets/art/enemies/e6_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "熔窟深处，一座熄灭多年的古炉忽地亮起余火，炉膛里传出低沉的人声。"},
            {"who": "npc", "text": "……还有人来？这炉火，足足等了百年。"},
            {"who": "npc", "text": "炉心尚有一钱真火。你若受得住，便拿去；受不住，便走。"}
        ],
        "choices": [
            {"text": "引炉中真火淬炼己身", "action": "generic", "give": {"fate": 5}, "hint": "机缘 +5", "lines": ["真火入体，经脉如遭雷噬。片刻后痛楚尽消，你只觉筋骨如新。"]},
            {"text": "取炉底的火炭与矿料", "action": "generic", "give": {"minerals": {"chitong": 1, "xuantie": 1}}, "hint": "赤铜矿 ×1 · 玄铁矿 ×1", "lines": ["炉底的火炭尚温，你从中拣出两块上好的矿料。"]},
            {"text": "向古炉一拜，转身离去", "action": "generic", "give": {"fate": 2}, "hint": "机缘 +2", "lines": ["你朝古炉郑重一拜。炉火晃了晃，像是在回应。"]}
        ]
    },
    {
        "id": "trial_chiyan_lizard",
        "type": "trial",
        "level": 2,
        "context": "trial",
        "title": "火蜥蜕",
        "trial_id": "trial_chiyan",
        "trial_key": "chiyan",
        "npc": {"name": "火蜥", "title": "熔窟中的赤鳞灵兽", "portrait": "res://assets/art/enemies/beast_2_portrait.png", "portrait_fallback": "res://assets/art/enemies/e2_portrait.png"},
        "dialogue": [
            {"who": "narrator", "text": "岩缝间热浪翻涌。一条火蜥正伏在石上，缓缓褪下旧皮。"},
            {"who": "narrator", "text": "那层蜕皮遇风不化，反透出烧灼般的暗红光亮。"},
            {"who": "npc", "text": "（火蜥警觉地抬起头，吐了吐信子）"}
        ],
        "choices": [
            {"text": "屏息取走蜕下的火蜥皮", "action": "generic", "give": {"ingredients": {"zhusha": 1, "leijimu": 1}}, "hint": "朱砂 ×1 · 雷击木 ×1", "lines": ["你屏息凝神，取走那层蜕皮。火蜥懒懒地甩了甩尾，并未理会。"]},
            {"text": "不惊动它，悄然退开", "action": "generic", "give": {"fate": 4}, "hint": "机缘 +4", "lines": ["你缓缓退到岩壁之外。与灵兽相安，心镜自明。"]}
        ]
    },
    {
        "id": "trial_chiyan_vein",
        "type": "trial",
        "level": 2,
        "context": "trial",
        "title": "赤脉晶簇",
        "trial_id": "trial_chiyan",
        "trial_key": "chiyan",
        "npc": {"name": "老矿工", "title": "守着晶簇的采掘人", "portrait": "res://assets/art/enemies/e3_portrait.png", "face": "res://assets/art/enemies/e3_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "洞壁上一丛赤色晶簇正泛着暖光。一个满脸炉灰的老矿工拦住你，嘿嘿一笑。"},
            {"who": "npc", "text": "这晶簇是我先瞧见的。少侠若肯分我一半，我教你个采晶的法子。"}
        ],
        "choices": [
            {"text": "依他说的法子凿下晶簇", "action": "generic", "give": {"minerals": {"chitong": 2}}, "hint": "赤铜矿 ×2", "lines": ["老矿工在一旁指点，你凿下两块品相极佳的赤铜矿。"]},
            {"text": "以地火余温炼化晶簇", "action": "generic", "give": {"fate": 4}, "hint": "机缘 +4", "lines": ["你在晶簇前盘膝而坐，借地火余温吐纳。良久，修为又进一分。"]},
            {"text": "拱手相让，另寻别处", "action": "generic", "give": {"fate": 1, "coins": 6}, "hint": "机缘 +1 · 银两 +6", "lines": ["老矿工咧嘴一笑，塞给你几个铜板：「买卖不成仁义在！」"]}
        ]
    },
    {
        "id": "trial_xuanbing_coffin",
        "type": "trial",
        "level": 3,
        "context": "trial",
        "title": "冰棺遗剑",
        "trial_id": "trial_xuanbing",
        "trial_key": "xuanbing",
        "npc": {"name": "寒渊剑魂", "title": "冰棺中不散的残念", "portrait": "res://assets/art/heroes/qing_portrait.png", "face": "res://assets/art/heroes/qing_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "冰窟深处立着一口冰棺，棺中平放着一柄断剑，剑身覆满霜花。"},
            {"who": "npc", "text": "……后来人，莫要贪这柄剑。它斩过的人，比它救过的人多。"},
            {"who": "you", "text": "剑既已断，为何还留在这里？"},
            {"who": "npc", "text": "留着，是叫后来人知道——有些东西，比剑更重要。"}
        ],
        "choices": [
            {"text": "以剑礼相拜，然后离开", "action": "generic", "give": {"fate": 6}, "hint": "机缘 +6", "lines": ["你郑重行了一礼，退出冰窟。回头望去，棺中寒芒一闪而逝。"]},
            {"text": "拿起断剑，收入行囊", "action": "generic", "give": {"fate": 3, "minerals": {"hanyin": 1}}, "hint": "机缘 +3 · 寒银矿 ×1", "lines": ["断剑入手奇寒。剑柄上嵌着一粒寒银，被你小心取下。"]},
            {"text": "在棺前静立片刻", "action": "generic", "give": {"fate": 4}, "hint": "机缘 +4", "lines": ["冰窟无声。你站着，听自己的呼吸渐渐与落雪同频。"]}
        ]
    },
    {
        "id": "trial_xuanbing_lotus",
        "type": "trial",
        "level": 3,
        "context": "trial",
        "title": "寒潭雪莲",
        "trial_id": "trial_xuanbing",
        "trial_key": "xuanbing",
        "npc": {"name": "守莲人", "title": "寒潭边垂钓的隐士", "portrait": "res://assets/art/heroes/mo_portrait.png", "face": "res://assets/art/heroes/mo_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "寒潭中央浮着一朵雪莲，花瓣凝霜。潭边一个披蓑衣的隐士头也不抬地垂着钓。"},
            {"who": "npc", "text": "那莲花，等的是有缘人。你若伸手便折，它便化了；你若静候，它自有馈赠。"}
        ],
        "choices": [
            {"text": "静立雪中，等雪停", "action": "generic", "give": {"fate": 5, "ingredients": {"hantanlian": 1}}, "hint": "机缘 +5 · 寒潭莲 ×1", "lines": ["雪停时，一片花瓣轻轻落进你的掌心，凝成一枚寒潭莲。"]},
            {"text": "取出一枚丹药，放在潭边", "action": "generic", "give": {"fate": 3, "ingredients": {"yuehualu": 1}}, "hint": "机缘 +3 · 月华露 ×1", "lines": ["隐士终于抬眼一笑：「有心了。」他将一小瓶月华露递了过来。"]},
            {"text": "向隐士求教寒潭的来历", "action": "generic", "give": {"fate": 4}, "hint": "机缘 +4", "lines": ["隐士讲了一段旧事，末了道：「寒潭无心，却能照见人心。」"]}
        ]
    },
    {
        "id": "trial_xuanbing_mirror",
        "type": "trial",
        "level": 3,
        "context": "trial",
        "title": "寒潭照影",
        "trial_id": "trial_xuanbing",
        "trial_key": "xuanbing",
        "npc": {"name": "潭中倒影", "title": "另一个你", "portrait": "res://assets/art/heroes/mo_portrait.png", "face": "res://assets/art/heroes/mo_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "潭水无波，倒影里的你却抬起头，冲你咧嘴一笑。"},
            {"who": "npc", "text": "你怕什么？说出来，声音就不会在梦里追着你了。"},
            {"who": "you", "text": "……"}
        ],
        "choices": [
            {"text": "直面心中所惧", "action": "generic", "give": {"fate": 6}, "hint": "机缘 +6", "lines": ["你说出了那个藏了很久的名字。倒影点点头，散作了一圈涟漪。"]},
            {"text": "闭目不语，转身便走", "action": "generic", "give": {"fate": 3}, "hint": "机缘 +3", "lines": ["你转身离开。身后传来一声轻笑，随即归于寂静。"]}
        ]
    },
    {
        "id": "trial_xingyun_echo",
        "type": "trial",
        "level": 4,
        "context": "trial",
        "title": "古战残魂",
        "trial_id": "trial_xingyun",
        "trial_key": "xingyun",
        "npc": {"name": "残魂老兵", "title": "星陨古战 · 未散的战意", "portrait": "res://assets/art/enemies/e4_portrait.png", "face": "res://assets/art/enemies/e4_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "满地断刃间，一道半透明的老卒虚影仍在重复着挥舞长矛的动作。"},
            {"who": "npc", "text": "……第七阵，第七阵还没守完。你……你看见我的弟兄了吗？"},
            {"who": "you", "text": "（四野无声，只有风声掠过枯骨）"}
        ],
        "choices": [
            {"text": "听他说完最后一战", "action": "generic", "give": {"fate": 6}, "hint": "机缘 +6", "lines": ["你听他讲完那一场血战。虚影立正，朝你行了个军礼，化作点点星辉。"]},
            {"text": "为他收敛遗骨", "action": "generic", "give": {"fate": 4, "coins": 16}, "hint": "机缘 +4 · 银两 +16", "lines": ["你把枯骨收拢，掩在背风的石后。石缝里，压着一串旧铜钱。"]},
            {"text": "拔剑为他超度", "action": "generic", "give": {"fate": 3}, "hint": "机缘 +3", "lines": ["剑光一闪，虚影长舒一口气：「好快的剑……多谢。」"]}
        ]
    },
    {
        "id": "trial_xingyun_meteor",
        "type": "trial",
        "level": 4,
        "context": "trial",
        "title": "陨星余烬",
        "trial_id": "trial_xingyun",
        "trial_key": "xingyun",
        "npc": {"name": "陨坑老匠", "title": "守着陨铁的铸剑人", "portrait": "res://assets/art/enemies/e3_portrait.png", "face": "res://assets/art/enemies/e3_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "巨大的陨坑中央，一块星陨铁还在冒着幽幽紫火。坑边一个老匠正眯着眼敲打。"},
            {"who": "npc", "text": "好铁啊……可我这把老骨头，怕是等不到把它铸成剑的那天了。"}
        ],
        "choices": [
            {"text": "帮他凿下一块星陨铁", "action": "generic", "give": {"minerals": {"xingyun": 1, "lingyu": 1}}, "hint": "星陨铁 ×1 · 灵玉原石 ×1", "lines": ["你一锤一凿，总算敲下两块矿料。老匠把其中一块塞给了你。"]},
            {"text": "以心法引星力入体", "action": "generic", "give": {"fate": 6}, "hint": "机缘 +6", "lines": ["你盘坐在陨坑边，引那缕星辉入体。丹田之中，仿佛多了一点星火。"]},
            {"text": "拾一块余烬旁的小石子", "action": "generic", "give": {"fate": 2}, "hint": "机缘 +2", "lines": ["石子不大，却隐隐透着一丝星辉。你把它收进了随身的布袋。"]}
        ]
    },
    {
        "id": "trial_xingyun_wolf",
        "type": "trial",
        "level": 4,
        "context": "trial",
        "title": "星狼啸月",
        "trial_id": "trial_xingyun",
        "trial_key": "xingyun",
        "npc": {"name": "银甲星狼", "title": "星陨古战 · 银甲狼王", "portrait": "res://assets/art/enemies/beast_4_portrait.png", "portrait_fallback": "res://assets/art/enemies/e1_portrait.png"},
        "dialogue": [
            {"who": "narrator", "text": "残月之下，一头披着银甲的星狼独立崖头。它引颈长啸，声浪滚滚，震得断刃嗡鸣。"},
            {"who": "npc", "text": "嗷——呜——"},
            {"who": "you", "text": "（这啸声里，似有战意，也似有悲凉）"}
        ],
        "choices": [
            {"text": "以啸声相和", "action": "generic", "give": {"fate": 6}, "hint": "机缘 +6", "lines": ["你运气长啸。星狼一顿，回头望了你一眼，目光竟柔和下来。"]},
            {"text": "运功抵御啸声，静观其变", "action": "generic", "give": {"fate": 4}, "hint": "机缘 +4", "lines": ["你抱元守一，任啸声如潮水般来去。待风声止息，心已如止水。"]},
            {"text": "悄悄避开它的视线", "action": "generic", "give": {"fate": 2}, "hint": "机缘 +2", "lines": ["你压低身形，绕过崖头。衣角却被一块星陨铁绊了个正着。"]}
        ]
    },
    {
        "id": "trial_taixu_intent",
        "type": "trial",
        "level": 5,
        "context": "trial",
        "title": "壁上剑意",
        "trial_id": "trial_taixu",
        "trial_key": "taixu",
        "npc": {"name": "太虚剑灵", "title": "墟中不灭的剑意", "portrait": "res://assets/art/enemies/beast_5_portrait.png", "portrait_fallback": "res://assets/art/enemies/e6_portrait.png"},
        "dialogue": [
            {"who": "narrator", "text": "断壁残垣之间，一道剑痕自石壁顶端斜斜劈下，深及三尺。剑痕旁，一道身影负手而立。"},
            {"who": "npc", "text": "这一剑，我练了四十年。你看懂了，便算有缘；看不懂，也不必强求。"}
        ],
        "choices": [
            {"text": "凝神参悟剑意", "action": "generic", "give": {"fate": 8}, "hint": "机缘 +8", "lines": ["你盯着那道剑痕，只觉得一道冷光在神魂之中缓缓游走。"]},
            {"text": "以指尖摹刻剑痕", "action": "generic", "give": {"fate": 5}, "hint": "机缘 +5", "lines": ["你依着剑痕去势比划，指尖隐隐有锋芒。"]},
            {"text": "自思所学，与之印证", "action": "generic", "give": {"fate": 4}, "hint": "机缘 +4", "lines": ["你将自己的剑理与壁上剑意一一印证，若有所得。"]}
        ]
    },
    {
        "id": "trial_taixu_stele",
        "type": "trial",
        "level": 5,
        "context": "trial",
        "title": "万法归寂碑",
        "trial_id": "trial_taixu",
        "trial_key": "taixu",
        "npc": {"name": "古碑之灵", "title": "太虚古墟 · 守碑人", "portrait": "res://assets/art/enemies/e4_portrait.png", "face": "res://assets/art/enemies/e4_face.png"},
        "dialogue": [{"who": "narrator", "text": "残墟中央立着一块巨碑，碑上刻着八个大字：万法归寂，唯念不灭。"}, {"who": "npc", "text": "年轻人，你为何而来？"}],
        "choices": [
            {"text": "「为护一人而来。」", "action": "generic", "give": {"fate": 7}, "hint": "机缘 +7", "lines": ["碑面微光一闪，你的名字凭空浮现在碑侧，很快又隐去。"]},
            {"text": "「为登绝顶而来。」", "action": "generic", "give": {"fate": 6}, "hint": "机缘 +6", "lines": ["古碑之灵朗声大笑：「好！有志气。可惜绝顶之上，风大得很。」"]},
            {"text": "不答，只是长揖到地", "action": "generic", "give": {"fate": 4}, "hint": "机缘 +4", "lines": ["古碑之灵沉默良久，轻声道：「……不错。」"]}
        ]
    },
    {
        "id": "trial_taixu_illusion",
        "type": "trial",
        "level": 5,
        "context": "trial",
        "title": "太虚宫阙",
        "trial_id": "trial_taixu",
        "trial_key": "taixu",
        "npc": {"name": "太虚幻影", "title": "你心底的自己", "portrait": "res://assets/art/heroes/mo_portrait.png", "face": "res://assets/art/heroes/mo_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "转身之间，残墟忽然化作一座金碧辉煌的宫阙。殿上华座空悬，堂下跪满了人。"},
            {"who": "npc", "text": "坐上去吧。从此万人敬仰，再无人能伤你分毫。"},
            {"who": "you", "text": "（这真的是我想要的吗？）"}
        ],
        "choices": [
            {"text": "挥剑斩破幻象", "action": "generic", "give": {"fate": 8}, "hint": "机缘 +8", "lines": ["剑光落处，宫阙如镜破碎。你睁开眼，仍站在废墟之中。"]},
            {"text": "静观其变", "action": "generic", "give": {"fate": 5}, "hint": "机缘 +5", "lines": ["你静静看着。宫阙、人影渐渐淡去，只余风声。"]},
            {"text": "走上殿去，坐在华座之上", "action": "generic", "give": {"fate": 3, "coins": 30}, "hint": "机缘 +3 · 银两 +30", "lines": ["华座冰凉。幻象散去时，你的掌心多了一捧碎银，像是谁的一声叹息。"]}
        ]
    },
    {
        "id": "alchemy_smoke_spirit",
        "type": "story",
        "level": 1,
        "context": "alchemy",
        "title": "炉烟化灵",
        "once_flag": "alchemy_smoke",
        "weight": 1.2,
        "npc": {"name": "药烟小童", "title": "丹炉里的一缕药烟", "portrait": "res://assets/art/enemies/e2_portrait.png", "face": "res://assets/art/enemies/e2_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "丹炉里升起一缕药烟，在半空中盘绕不去，竟渐渐化成一个巴掌大的小童。"},
            {"who": "npc", "text": "好香……好香！是你把我炼出来的吗？"},
            {"who": "npc", "text": "我活不了多久啦。你若有话想问丹道，趁现在问吧。"}
        ],
        "choices": [
            {"text": "问他丹道玄机", "action": "generic", "give": {"fate": 2}, "set_flag": "alchemy_smoke", "hint": "机缘 +2", "lines": ["小童摇头晃脑念了一段口诀。你只觉灵台一清，许多丹理豁然开朗。"]},
            {
                "text": "问他丹炉里的秘密",
                "action": "generic",
                "give": {"fate": 1, "ingredients": {"xuejiecao": 1}},
                "set_flag": "alchemy_smoke",
                "hint": "机缘 +1 · 血竭草 ×1",
                "lines": ["「炉底第三块砖下……藏着前人留下的半株灵草。」小童说完，化作一缕青烟散了。"]
            },
            {"text": "轻轻吹散药烟", "action": "generic", "give": {"fate": 1}, "set_flag": "alchemy_smoke", "hint": "机缘 +1", "lines": ["药烟散了，屋里只剩一缕余香。"]}
        ]
    },
    {
        "id": "alchemy_herb_merchant",
        "type": "help",
        "level": 1,
        "context": "alchemy",
        "title": "药商闻香",
        "weight": 1.2,
        "npc": {"name": "行脚药商", "title": "闻香而来的买卖人", "portrait": "res://assets/art/enemies/e4_portrait.png", "face": "res://assets/art/enemies/e4_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "丹房的门帘被人掀开，一个背着药箱的行脚商人探头进来，贪婪地吸了吸鼻子。"},
            {"who": "npc", "text": "好丹香！……少侠，你这丹房里的药材，可有余裕匀我一些？"},
            {"who": "npc", "text": "我出双倍价钱，绝不亏待你。"}
        ],
        "choices": [
            {"text": "把富余的药材卖给他", "action": "help_sell", "kinds": ["ingredient"], "hint": "按市价两倍收 · 机缘 +2"},
            {"text": "摇头婉拒", "action": "help_decline", "hint": "机缘 -1，并失去一份随机资源"}
        ]
    },
    {
        "id": "alchemy_disciple",
        "type": "help",
        "level": 2,
        "context": "alchemy",
        "title": "药童求教",
        "npc": {"name": "丹房药童", "title": "蹲在门槛上的小童", "portrait": "res://assets/art/enemies/e2_portrait.png", "face": "res://assets/art/enemies/e2_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "一个小药童捧着卷残破的丹经，蹲在门槛上，眼巴巴地望着你。"},
            {"who": "npc", "text": "师父说我不成器……可我真的想学炼丹。少侠，你能不能教教我？"},
            {"who": "you", "text": "（他怀里的丹经，边角都翻烂了）"}
        ],
        "choices": [
            {"text": "赠他一株赤灵芝", "action": "generic", "cost": {"ingredients": {"chilingzhi": 1}}, "give": {"fate": 3}, "hint": "赤灵芝 -1 · 机缘 +3", "lines": ["药童接过赤灵芝，欢天喜地地跑了。"]},
            {"text": "教他一句丹诀", "action": "generic", "give": {"fate": 2}, "hint": "机缘 +2", "lines": ["你随口指点了几句火候的窍门。药童听得眼睛发亮。"]},
            {"text": "摆手让他回去", "action": "decline", "hint": "机缘 -1，并失去一份随机资源"}
        ]
    },
    {
        "id": "alchemy_furnace_ash",
        "type": "story",
        "level": 1,
        "context": "alchemy",
        "title": "炉灰余温",
        "once_flag": "alchemy_ash",
        "npc": {"name": "烧火老仆", "title": "丹房炉工", "portrait": "res://assets/art/enemies/e3_portrait.png", "face": "res://assets/art/enemies/e3_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "炉火将熄，烧火的老仆拿铁钩拨开炉灰，忽然「咦」了一声。"},
            {"who": "npc", "text": "少侠，你瞧这炉灰里埋着的——半张烧不化的纸，上面好像有字。"},
            {"who": "you", "text": "（焦黄的纸角上，写满了密密麻麻的批注）"}
        ],
        "choices": [
            {"text": "细细研读残页", "action": "generic", "give": {"fate": 2}, "set_flag": "alchemy_ash", "hint": "机缘 +2", "lines": ["残页上记着前人的火候心得，虽只余半篇，却字字珠玑。"]},
            {
                "text": "把残页收入怀中",
                "action": "generic",
                "give": {"fate": 1, "ingredients": {"xuejiecao": 1}},
                "set_flag": "alchemy_ash",
                "hint": "机缘 +1 · 血竭草 ×1",
                "lines": ["你把残页叠好收起。夹层里竟还夹着一株干透的血竭草。"]
            },
            {"text": "拢起炉灰，重新生火", "action": "generic", "give": {"fate": 1}, "set_flag": "alchemy_ash", "hint": "机缘 +1", "lines": ["你把炉灰拢回炉膛，搁上两块新炭。火光映着丹房，暖融融的。"]}
        ]
    },
    {
        "id": "alchemy_night_raider",
        "type": "help",
        "level": 2,
        "context": "alchemy",
        "title": "夜半偷药人",
        "npc": {"name": "蒙面偷药人", "title": "夜半潜入丹房的不速之客", "portrait": "res://assets/art/enemies/e5_portrait.png", "face": "res://assets/art/enemies/e5_face.png"},
        "dialogue": [
            {"who": "narrator", "text": "夜半时分，丹房传来窸窣的响动。你推门一看，一个蒙面人正往怀里揣你的药材。"},
            {"who": "npc", "text": "别、别喊！我娘病重，实在抓不起药了……"},
            {"who": "you", "text": "（他的手抖得厉害）"}
        ],
        "choices": [
            {"text": "喝止他，讨回药材", "action": "generic", "give": {"fate": 2, "coins": 5}, "hint": "机缘 +2 · 银两 +5", "lines": ["蒙面人慌忙把药材放回原处，又丢下几枚铜板，转身翻窗跑了。"]},
            {"text": "放他走，问明缘由", "action": "generic", "give": {"fate": 3}, "hint": "机缘 +3", "lines": ["你拦下他，问清缘由，又指点了他一味替代的草药。蒙面人千恩万谢而去。"]},
            {"text": "扭送见官", "action": "generic", "give": {"fate": 1, "coins": 10}, "hint": "机缘 +1 · 银两 +10", "lines": ["巡夜的差役闻声赶来，把人带走，临行前赏了你几两银子。"]}
        ]
    }
]

# ============================================================
# 静态查询
# ============================================================

static func all_events() -> Array:
    return EVENTS


static func get_event(id: String) -> Dictionary:
    for raw in EVENTS:
        if typeof(raw) == TYPE_DICTIONARY and str((raw as Dictionary).get("id", "")) == id:
            return raw as Dictionary
    return {}


static func events_for_context(context: String) -> Array:
    var out: Array = []
    for raw in EVENTS:
        if str((raw as Dictionary).get("context", "")) == context:
            out.append(raw)
    return out


static func hall_events() -> Array:
    return events_for_context(CONTEXT_HALL)


static func battle_events() -> Array:
    return events_for_context(CONTEXT_BATTLE)


static func trial_events() -> Array:
    return events_for_context(CONTEXT_TRIAL)


static func alchemy_events() -> Array:
    return events_for_context(CONTEXT_ALCHEMY)


## trial_id 或 trial_key（"trial_qingluo" / "qingluo"）都能查到对应试炼事件池。
static func events_for_trial(trial_id_or_key: String) -> Array:
    var out: Array = []
    for raw in EVENTS:
        var ev: Dictionary = raw as Dictionary
        if str(ev.get("context", "")) != CONTEXT_TRIAL:
            continue
        if str(ev.get("trial_id", "")) == trial_id_or_key or str(ev.get("trial_key", "")) == trial_id_or_key:
            out.append(raw)
    return out


static func duel_events() -> Array:
    var out: Array = []
    for raw in hall_events():
        if str((raw as Dictionary).get("type", "")) == "duel":
            out.append(raw)
    return out


static func helper_events() -> Array:
    var out: Array = []
    for raw in battle_events():
        var ev: Dictionary = raw as Dictionary
        if not ev.has("helper"):
            continue
        var h: Variant = ev.get("helper", {})
        if h is Dictionary and not bool((h as Dictionary).get("scam", false)):
            out.append(raw)
    return out


static func scam_events() -> Array:
    var out: Array = []
    for raw in battle_events():
        var ev: Dictionary = raw as Dictionary
        var h: Variant = ev.get("helper", {})
        if h is Dictionary and bool((h as Dictionary).get("scam", false)):
            out.append(raw)
    return out


static func ally_events() -> Array:
    var out: Array = []
    for raw in battle_events():
        if (raw as Dictionary).has("ally"):
            out.append(raw)
    return out


static func type_label(type_id: String) -> String:
    return str(TYPE_LABELS.get(type_id, type_id))


static func context_label(context: String) -> String:
    return str(CONTEXT_LABELS.get(context, context))


static func counts() -> Dictionary:
    var out: Dictionary = {"total": EVENTS.size(), "hall": 0, "battle": 0, "trial": 0, "alchemy": 0, "trials": {}}
    for raw in EVENTS:
        var ev: Dictionary = raw as Dictionary
        var ctx: String = str(ev.get("context", ""))
        if out.has(ctx):
            out[ctx] = int(out[ctx]) + 1
        if ctx == CONTEXT_TRIAL:
            var tid: String = str(ev.get("trial_id", ""))
            var tm: Dictionary = out["trials"]
            tm[tid] = int(tm.get(tid, 0)) + 1
    return out


## 自检：返回问题列表；空数组表示事件目录完整可用。QA / 测试可直接调用。
static func validate() -> Array:
    var problems: Array = []
    var seen: Dictionary = {}
    var required: Array = ["id", "type", "level", "context", "title", "dialogue", "choices"]
    var c: Dictionary = counts()
    for raw in EVENTS:
        if not (raw is Dictionary):
            problems.append("EVENTS 中存在非 Dictionary 项")
            continue
        var ev: Dictionary = raw as Dictionary
        var id: String = str(ev.get("id", ""))
        for k in required:
            if not ev.has(k):
                problems.append("%s 缺少字段 %s" % [id, k])
        if id == "":
            problems.append("事件缺少 id")
        elif seen.has(id):
            problems.append("事件 id 重复: %s" % id)
        seen[id] = true
        var lv: int = int(ev.get("level", 0))
        if lv < 1 or lv > LEVEL_STARS_MAX:
            problems.append("%s level 超出 1..5: %d" % [id, lv])
        if not CONTEXTS.has(str(ev.get("context", ""))):
            problems.append("%s context 非法: %s" % [id, str(ev.get("context", ""))])
        if not (ev.get("dialogue", null) is Array) or (ev.get("dialogue", []) as Array).is_empty():
            problems.append("%s dialogue 为空" % id)
        if not (ev.get("choices", null) is Array) or (ev.get("choices", []) as Array).is_empty():
            problems.append("%s choices 为空" % id)
        var npc_raw: Variant = ev.get("npc", {})
        if not (npc_raw is Dictionary) or str((npc_raw as Dictionary).get("name", "")) == "":
            problems.append("%s 缺少 npc.name" % id)
        if str(ev.get("context", "")) == CONTEXT_TRIAL:
            if str(ev.get("trial_id", "")) == "":
                problems.append("%s 缺少 trial_id" % id)
            elif not TRIAL_IDS.has(str(ev.get("trial_id", ""))):
                problems.append("%s trial_id 未知: %s" % [id, str(ev.get("trial_id", ""))])
        if str(ev.get("type", "")) == "duel" and str(ev.get("enemy_id", "")) == "":
            problems.append("%s 对战事件缺少 enemy_id" % id)
        if str(ev.get("context", "")) == CONTEXT_BATTLE:
            if not ev.has("helper") and not ev.has("ally"):
                problems.append("%s 战斗事件缺少 helper/ally" % id)
        var chs: Array = ev.get("choices", [])
        for i in range(chs.size()):
            var ch: Variant = chs[i]
            if not (ch is Dictionary) or str((ch as Dictionary).get("text", "")) == "":
                problems.append("%s choices[%d] 缺少 text" % [id, i])
    if int(c.get("hall", 0)) < 8:
        problems.append("大厅事件不足 8：%d" % int(c.get("hall", 0)))
    if int(c.get("battle", 0)) < 6:
        problems.append("战斗事件不足 6：%d" % int(c.get("battle", 0)))
    if int(c.get("alchemy", 0)) < 3:
        problems.append("炼药事件不足 3：%d" % int(c.get("alchemy", 0)))
    var tm: Dictionary = c.get("trials", {})
    for tid in TRIAL_IDS:
        if int(tm.get(tid, 0)) < 2:
            problems.append("试炼 %s 事件不足 2：%d" % [str(tid), int(tm.get(tid, 0))])
    var base_problems: int = problems.size()
    return problems

