extends PanelContainer
signal closed

const TOPICS := [["general", "总 览"], ["battle", "战 斗"], ["alchemy", "炼 丹"], ["cultivation", "闭 关"], ["wanxiang", "新 篇"], ["lan", "联 机"]]
var initial_topic: String = "general"
var _topic: String = "general"
var _tab_row: HBoxContainer
var _scroll: ScrollContainer
var _content: VBoxContainer

func _ready() -> void:
    _topic = initial_topic
    if not ["general", "battle", "alchemy", "cultivation", "wanxiang", "lan"].has(_topic):
        _topic = "general"
    custom_minimum_size = Vector2(900, 610)
    UIStyle.style_panel(self, 28, Color(0.04, 0.056, 0.078, 0.985), UIStyle.C_GOLD_D, 2)
    var v := UIStyle.vbox(10)
    add_child(v)
    var head := UIStyle.hbox(12)
    head.add_child(UIStyle.brush("江湖指引", 48, UIStyle.C_GOLD_L))
    var sub := UIStyle.label("梦里江湖，规矩先明", 20, UIStyle.C_DIM)
    sub.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    sub.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
    head.add_child(sub)
    var close_btn := UIStyle.button("合 上", "ghost", 21, 110)
    close_btn.pressed.connect(func(): closed.emit())
    head.add_child(close_btn)
    v.add_child(head)
    _tab_row = UIStyle.hbox(8)
    v.add_child(_tab_row)
    v.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 2))
    _scroll = ScrollContainer.new()
    _scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
    _scroll.get_v_scroll_bar().custom_minimum_size.x = 10
    _scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
    _scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
    _scroll.custom_minimum_size = Vector2(0, 400)
    _scroll.follow_focus = true
    _content = UIStyle.vbox(8)
    _content.custom_minimum_size.x = 812
    _content.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    _scroll.add_child(_content)
    v.add_child(_scroll)
    _rebuild_tabs()
    _show_topic(_topic)

func _rebuild_tabs() -> void:
    UIStyle.clean(_tab_row)
    for item in TOPICS:
        var tid := str(item[0])
        var b := UIStyle.button(str(item[1]), "primary" if tid == _topic else "secondary", 22, 128)
        b.pressed.connect(func(): _show_topic(tid))
        _tab_row.add_child(b)

func _show_topic(tid: String) -> void:
    _topic = tid
    _rebuild_tabs()
    UIStyle.clean(_content)
    for block in _get_blocks(tid):
        if block.has("h"):
            _content.add_child(UIStyle.spacer(4))
            _content.add_child(UIStyle.label(str(block["h"]), 28, UIStyle.C_GOLD_L))
        elif block.has("quote"):
            var p := UIStyle.panel(10, Color(0.05, 0.07, 0.09, 0.65), Color(0.55, 0.47, 0.30, 0.45), 1, false)
            var q := UIStyle.label(str(block["quote"]), 21, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
            q.custom_minimum_size.x = 760
            p.add_child(q)
            _content.add_child(p)
        elif block.has("li"):
            var row := UIStyle.hbox(8)
            var dot := UIStyle.label("◆", 14, UIStyle.C_GOLD)
            dot.custom_minimum_size.x = 20
            row.add_child(dot)
            var txt := UIStyle.label(str(block["li"]), 21, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
            txt.custom_minimum_size.x = 760
            txt.size_flags_horizontal = Control.SIZE_EXPAND_FILL
            row.add_child(txt)
            _content.add_child(row)
        else:
            var l := UIStyle.label(str(block.get("t", "")), 21, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
            l.custom_minimum_size.x = 800
            _content.add_child(l)
    _scroll.scroll_vertical = 0

func _get_blocks(topic: String) -> Array:
    match topic:
        "battle":
            return [
                {"h": "一、回合与内力"},
                {"t": "战斗为 1 对 1 回合制。每回合开始时：清空上一回合的护盾，回复 3 点内力，抽 5 张牌（牌堆抽空会自动洗回弃牌堆）。护盾可以抵消等量伤害，但会在自己下个回合开始时消失。"},
                {"li": "你每回合的基础内力为 3 点；部分卡牌和丹药能临时增加内力，回合结束后剩余内力不保留。"},
                {"li": "点击手牌选中，再点击敌人或「出牌」按钮施展；双击卡牌可快速出牌。右键、Esc 可取消选牌。"},
                {"li": "「结束回合」或按空格键结束本回合，对方行动后进入你的下一回合。敌方头顶的意图气泡会提前显示其下一步行动。"},
                {"h": "二、伤害与状态"},
                {"li": "攻击：每段伤害 = 牌面 + 力量；虚弱时 ×0.75，易伤时 ×1.5（向下取整）。多段攻击每段分别计算力量。"},
                {"li": "力量：每段攻击伤害 +N，整场战斗持续。"},
                {"li": "中毒：回合开始时失去 N 点气血（无视护盾），然后层数 -1。"},
                {"li": "易伤：受到的攻击伤害 +50%，回合结束时层数 -1；虚弱：造成的攻击伤害 -25%，回合结束时层数 -1。"},
                {"li": "回春：回合开始回复 N 点气血，然后层数 -1；定身：跳过下一个回合。"},
                {"li": "护盾会先抵消伤害；标注「无视护盾」的攻击会直接扣血。失去气血（如孤注一掷、心剑通明）无视护盾。"},
                {"h": "三、命格被动与丹囊"},
                {"li": "墨无涯：每回合第一张【剑招】牌伤害 +3。"},
                {"li": "苏青鸾：每回合首次服用丹药额外回复 2 点气血。"},
                {"li": "清尘子：每回合首次获得护盾时额外获得 2 点护盾。"},
                {"li": "AI 悬赏与局域网切磋中都可点右下「丹囊」服用已炼成的丹药，不消耗内力，但每回合限服一枚，且服用后该枚丹药从行囊消失。炼丹与丹药详情见「炼丹」页。"},
                {"li": "赢下悬赏后三选一获得新牌；首胜可获额外修为与药材。江湖录中可查看全部武学图鉴。"},
                {"h": "四、敌人 AI"},
                {"t": "六位强敌各有固定的招式循环，并会在特定条件（如气血过低、你护盾过高、第 3 回合）使出特殊招式。看清意图，决定这一回合是攻、是守，还是先解毒。"}
            ]
        "alchemy":
            return [
                {"h": "一、炼丹三步"},
                {"li": "在「百草丹房」选择 1~3 味药材放入丹炉（点击药材添加，点击炉中药格可取出）。"},
                {"li": "选择火候：文火、武火或文武火。每张丹方都有自己的「火候」；选对火候，成丹品质会从良品起步，选错则大多只能成凡品。"},
                {"li": "点击「开炉炼丹」。若药材组合与丹方完全一致，即可成丹；否则会炸炉（返还一味药材，并获得少量丹道经验）。"},
                {"h": "二、品质与丹道"},
                {"t": "丹药分四品：凡品 → 良品 → 上品 → 绝品，数值依次提高。丹方列表右侧显示当前「丹道造诣」，炼丹成功会提升丹道经验；造诣越高，越容易炼出高品质丹药。苏青鸾的「丹心妙手」也会略微提升出丹品质。"},
                {"li": "右侧「丹方图谱」列出十三张丹方：点击条目可一键填药（药材不足时不会填入）。未知组合也可自由尝试；失败并不可怕，返还一味药材。"},
                {"li": "成丹后会自动收入丹囊。同一丹药可炼多枚、不同品质分开存放。"},
                {"h": "三、丹囊与战斗"},
                {"li": "在 AI 悬赏与局域网切磋中，右下角「丹囊」可查看并服用已炼的丹药：不耗内力，每回合限一枚；用后即消耗。"},
                {"li": "丹囊中的丹药数量与品质会在界面直接显示。连苏青鸾的药理被动也别忘了。"},
                {"t": "提示：初始药材足够炼出回春丹、凝神丹和烈阳丹。先炼几颗增强实力，再去找阿紫与铁山试试吧。"}
            ]
        "cultivation":
            return [
                {"h": "一、修为与穴窍"},
                {"t": "赢下悬赏可获得修为（首胜更多）。在「周天闭关」里消耗修为打通穴窍；打通后永久生效，对所有 AI 悬赏战斗有效。"},
                {"li": "任脉：气血、护盾、回春——让你更耐打。"},
                {"li": "督脉：攻击、第一张剑招、开局力量——让你的剑更利。"},
                {"li": "冲脉：丹药回复、开局施毒、每回合多抽牌——让丹道与节奏更顺。"},
                {"h": "二、打通规则"},
                {"li": "每条经脉的穴窍需要按顺序打通（前一穴窍点亮后，后一穴窍才会开启）。"},
                {"li": "选择穴窍后，右侧会显示其效果、消耗与所需修为；修为足够时点击「运转周天」即可打通。"},
                {"li": "每打通一个穴窍，境界便更上一层：凡尘 → 炼气 → 筑基 → 金丹 → 元婴。共 9 个穴窍。"},
                {"li": "穴窍、修炼等级、装备与灵宝的加成在 AI 悬赏与局域网切磋中都生效；联机要求双方修炼等级相差不超过 1 级。"},
                {"t": "提示：前期优先打通「命门」（所有攻击 +1）或「气海」（最大气血 +8），对通关帮助最直接。"}
            ]
        "wanxiang":
            return [
                {"quote": "「 剑、丹、符 之外，还有百工、商肆、秘境与奇遇——江湖万象，才刚铺开。 」"},
                {"h": "一、机缘与修炼等级"},
                {"t": "修炼等级不再只靠消耗：机缘（ Fate ）累积到阈值，修炼等级自动晋升：凡尘 → 炼气 → 筑基 → 金丹 → 元婴 → 化神 → 炼虚 → 合体 → 大乘 → 渡劫 → 羽化 → 登仙。机缘可在对战、秘境试炼、成功炼丹、打造装备、商肆交易、随机事件中获得，也会被事件扣除。"},
                {"li": "周天闭关的九处穴窍仍消耗修为（对战等获得）；穴窍、修炼等级、装备与灵宝的加成会一并进入 AI 悬赏与局域网切磋。"},
                {"li": "每提升一级修炼等级：最大气血 +2；Lv.5 起开局护盾 +1；Lv.8 起开局力量 +1。"},
                {"h": "二、百炼工坊（装备打造）"},
                {"t": "在「百炼工坊」用矿石与银两打造兵器、护甲、佩饰：兵器主攻、护甲主守、佩饰主奇。每件装备分凡/良/上/绝四品，品质越高加成越强；每个部位只能装备一件。"},
                {"li": "矿石来自秘境、对战与事件；银两来自对战、商肆出售与事件。"},
                {"li": "百炼锤（商肆工具）可令打造时上品/绝品概率 +10%。"},
                {"h": "三、江湖商肆"},
                {"t": "五类货品：百草矿物（药材/矿石）、百工器具（百炼锤/灵药碾/寻宝罗盘/商贾算盘）、神兵宝匣（开随机装备）、侠客装扮（称号/头像框/披风）、洞府装饰（陈设）。卖出模式可出售多余药材、矿物与装备。"},
                {"li": "每笔买卖都会增长机缘；商贾算盘可让买入 -10%、卖出 +10%。"},
                {"li": "装扮购入后自动换上，称号会显示在侠客帖；洞府陈设显示在落雁镇下方。"},
                {"h": "四、秘境试炼"},
                {"t": "秘境只在每周四 00:00–24:00 开启；每处秘境有修炼等级区间，只有当前等级落在区间内才可进入。每个秘境每周只能进入一次（以周四日期为本周记录）。"},
                {"li": "秘境有 5 处：青萝灵谷 Lv.1–2、赤焰熔窟 Lv.3–4、玄冰寒渊 Lv.5–6、星陨古战 Lv.7–8、太虚古墟 Lv.9–12。不同秘境的灵兽、灵宝、矿物、药材与随机事件不同。"},
                {"li": "进入后是横向推进的 2D 剧场：沿场景向左向右推进，每个子场景可能是灵兽战、资源、随机事件或灵宝；战斗同样先掷骰定先手。战败或放弃即止步，本周不可再入。"},
                {"li": "每个秘境首通必得对应灵宝（青木灵珠/赤焰精魄/玄冰玉魄/星陨残片/太虚剑意），并在通关后获得额外机缘与银两。"},
                {"h": "五、随机事件"},
                {"t": "落雁镇、秘境、炼药后、人机对战中都可能触发对话事件，事件分四类：对战事件、求助事件、援助事件、剧情事件。"},
                {"li": "对战事件：大厅中接下战书后与对手一战（先掷骰定先手）；胜得随机奖励（视事件等级），败则扣机缘与资源；拒绝同样会损失机缘与资源。人机对战中，剧情过后对手可能多一名援手——1 对 2，但援手气血清零便会退出。"},
                {"li": "求助事件：商贩想收购你的药材/矿物/装备，同意可换银两与机缘；乞讨者则只给机缘。援助事件：人机对战中你会获得一位战友（每回合助战），战后分你奖励；但其中也有骗子，要自己判断。"},
                {"li": "剧情事件：一段随机江湖小故事，没有奖励，却可能留下小彩蛋（江湖录与结局会记得）。"},
                {"h": "六、周目与掷骰"},
                {"t": "人机对战前先掷骰：双方各一颗，点数大者先手，平手重掷。每击败本周目全部六位悬赏后，可在论剑台顶部点击「入轮回」进入下一周目；周目无上限。"},
                {"li": "周目越高：敌人气血与伤害越高，悬赏的修为、机缘、银两、矿物与装备掉落越好。"},
                {"li": "周目只影响 AI 悬赏战斗；可反复挑战任何已解锁强敌刷取材料与机缘。"},
            ]
        "lan":
            return [
                {"h": "一、同袍论剑（局域网双人）"},
                {"t": "同一局域网内的两台电脑（或本机双开测试）可以各选一位命格，进行一场 1 对 1 的卡牌切磋。v2.0.0 起，双方可携带自己的修炼等级、穴窍、灵宝、已装备的装备和丹囊；命格被动照常生效。等级限制：双方修炼等级相差不得超过 1 级。"},
                {"li": "房主：进入「同袍论剑」→ 输入侠名 → 创建房间。界面会显示你的局域网 IP 与房间信息。"},
                {"li": "客人：进入「同袍论剑」→ 输入侠名 → 点「刷新附近房间」（局域网 UDP 发现）选择房间，或直接填写房主 IP → 加入房间。本机双开测试可填 127.0.0.1。"},
                {"li": "进入房间后双方各选命格、点「准备」；双方都准备好后，房主点「开始对局」。"},
                {"li": "联机先手由三骰决定：房主开盘时双方各掷三枚 d6，累计总点数大者先手，平手整组重掷。双方确认三骰结果后开战（人机局仍是各一颗骰）。"},
                {"li": "联机对战可携带：修炼等级、穴窍、灵宝、已装备的装备（合并为战斗加成），以及各自丹囊快照。每回合仍限服一枚丹药，用后消耗。"},
                {"li": "对战中：房主本地计算并同步权威状态，客人提交出牌 / 结束回合请求；客户端不会看到对方手牌。"},
                {"li": "每局结束可「再战一局」（返回房间重新准备）。对方掉线时会提示并返回房间或联机入口。"},
                {"h": "二、网络说明"},
                {"li": "ENet 对战端口：UDP 28777；局域网房间发现端口：UDP 28778。若无法连接，请确认同一 Wi-Fi/局域网，并在 Windows 防火墙中允许本游戏 / Godot 的专用网络访问。"},
                {"li": "若局域网无法广播发现，可直接用房主显示的 IP 手动加入。"},
                {"li": "若连接失败，请确认房主已创建房间且未被防火墙拦截；游戏会显示失败原因。"},
                {"h": "三、网络联机大厅"},
                {"t": "主界面中的「网络联机大厅」为未来规划的占位入口，当前版本明确标注【暂未开发】，不提供跨网络匹配。现版本只开放同局域网双人对战。"}
            ]
        _:
            return [
                {"quote": "「 一纸江湖，半盏浮生；剑、丹、符，不过一场不愿醒的梦。 」"},
                {"h": "一、你的江湖路"},
                {"t": "《一个武侠梦》是一款原创暗黑像素武侠卡牌对战游戏。你将在落雁镇夜泊，选择三位命格之一，以卡牌武学挑战六位悬赏强敌，在丹房炼丹合药，在闭关中打通周天经脉，并可与同局域网的好友切磋一局。"},
                {"li": "【论剑台】查看江湖悬赏榜 → 挑选强敌 → 进入卡牌对战。"},
                {"li": "【百草丹房】用战斗中获得的药材，选择火候与药材，炼制十三种丹药。"},
                {"li": "【周天闭关】消耗修为打通九处穴窍，提升气血、攻击与丹道能力。"},
                {"li": "【同袍论剑】局域网双人房间与联机对战；【网络联机大厅】当前未开放。"},
                {"li": "【秘境试炼】每周四开启，横向剧场，灵兽/灵宝/奇遇；【百炼工坊】打造装备；【江湖商肆】买卖材料、工具、装扮与装饰。"},
                {"li": "【周目与掷骰】人机对战前掷骰定先手；六悬赏全破后可入下一周目，周目无上限。"},
                {"li": "【江湖录】图鉴：武学卡牌、丹方、药材、强敌。"},
                {"h": "二、流程一览"},
                {"t": "选命格 → 论剑台 → 获胜选牌 / 得药材与修为 → 丹房炼丹 → 闭关通穴 → 挑战更强者。六位强敌全部击败，便可见到血月崖上的终幕。"},
                {"h": "三、随时可看"},
                {"t": "战斗界面顶部有「指引」按钮；炼丹、闭关、联机页面也有对应的说明。游戏会随时自动保存进度，主界面的「续写前缘」即可继续。"},
                {"quote": "建议第一次入江湖：先看「战斗」与「炼丹」两页，再开始你的第一场论剑。"}
            ]

func _unhandled_input(event: InputEvent) -> void:
    if event.is_action_pressed("ui_cancel"):
        closed.emit()
        get_viewport().set_input_as_handled()