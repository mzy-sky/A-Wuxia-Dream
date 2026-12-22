extends Control

## v1.1 百炼工坊 — 八式装备图纸 / 三槽佩戴 / 装备背包 / 当前总加成。
## 只调用 GameState / ExpansionData 公开 API，不直接改动全局数据。
## QA 入口：_craft_click(equip_id) -> Dictionary；_equip_click(uid) -> Dictionary；
##          _unequip_click(slot) -> Dictionary；_refresh_all()；_show_guide()。
## 状态：_last_craft = 最近一次 craft_equipment 返回值；_notice = 背包上方提示。

var app: Control
var screen_params: Dictionary = {}

const BG := "res://assets/art/backgrounds/forge.png"
const BG_FALLBACK := "res://assets/art/backgrounds/alchemy.png"
const SLOT_EMPTY_GLYPH := {"weapon": "剑", "armor": "甲", "accessory": "佩"}

var _coin_l: Label
var _fate_l: Label
var _equip_head_l: Label
var _equip_box: VBoxContainer
var _bag_head_l: Label
var _hint_l: Label
var _bag_scroll: ScrollContainer
var _bag_list: VBoxContainer
var _bonus_grid: GridContainer
var _hammer_box: VBoxContainer
var _recipe_head_l: Label
var _stock_flow: HFlowContainer
var _recipe_scroll: ScrollContainer
var _recipe_list: VBoxContainer
var _notice: String = ""
var _notice_kind: String = "info"
var _last_craft: Dictionary = {}
var _last_craft_uid: String = ""
var _refresh_queued: bool = false


func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    var bg := BG if ResourceLoader.exists(BG) else BG_FALLBACK
    UIStyle.add_bg(self, bg, 0.46)
    UIStyle.add_ambient(self, "ember", 16)
    _build()
    if not GameState.state_changed.is_connected(_on_state_changed):
        GameState.state_changed.connect(_on_state_changed)
    _refresh_all()


func _exit_tree() -> void:
    if GameState.state_changed.is_connected(_on_state_changed):
        GameState.state_changed.disconnect(_on_state_changed)


func on_escape() -> void:
    app.show_screen("hub")


# ============================================================
# 构建界面
# ============================================================

func _build() -> void:
    var band := ColorRect.new()
    band.color = Color(0.022, 0.032, 0.046, 0.86)
    band.position = Vector2(0, 0)
    band.size = Vector2(1280, 84)
    band.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(band)
    var bl := ColorRect.new()
    bl.color = UIStyle.C_GOLD_D
    bl.position = Vector2(0, 84)
    bl.size = Vector2(1280, 2)
    bl.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(bl)

    var back := UIStyle.button("返回落雁镇", "ghost", 20, 138)
    back.position = Vector2(20, 20)
    back.size = Vector2(138, 44)
    back.pressed.connect(func(): app.show_screen("hub"))
    add_child(back)
    var title := UIStyle.brush("百炼工坊", 56, UIStyle.C_GOLD_L)
    title.position = Vector2(172, 0)
    title.size = Vector2(280, 62)
    add_child(title)
    var sub := UIStyle.label("八式神兵图谱 · 三槽披挂 · 千锤百炼，方得神兵", 18, UIStyle.C_MIST)
    sub.position = Vector2(178, 58)
    sub.size = Vector2(560, 24)
    add_child(sub)

    var tr := UIStyle.hbox(8)
    tr.alignment = BoxContainer.ALIGNMENT_END
    tr.position = Vector2(760, 20)
    tr.size = Vector2(500, 44)
    add_child(tr)
    var cc := _make_chip("coin", "银", "银两 0", UIStyle.C_GOLD_L)
    _coin_l = cc["label"] as Label
    tr.add_child(cc["panel"] as Control)
    var fc := _make_chip("fate", "缘", "机缘 0", UIStyle.C_JADE_L)
    _fate_l = fc["label"] as Label
    tr.add_child(fc["panel"] as Control)
    var guide := UIStyle.button("工坊指引", "ghost", 19, 96)
    guide.pressed.connect(_show_guide)
    tr.add_child(guide)

    _build_equip_panel()
    _build_bag_panel()
    _build_recipe_panel()


func _build_equip_panel() -> void:
    var p := UIStyle.panel(12, Color(0.028, 0.042, 0.058, 0.93), Color(0.45, 0.38, 0.26, 0.85), 2)
    p.position = Vector2(20, 96)
    p.size = Vector2(330, 616)
    add_child(p)
    var v := UIStyle.vbox(5)
    p.add_child(v)
    var head := UIStyle.hbox(6)
    head.add_child(UIStyle.label("身上三槽", 23, UIStyle.C_GOLD_L))
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    head.add_child(sp)
    _equip_head_l = UIStyle.label("已装备 0 / 3", 16, UIStyle.C_MIST)
    head.add_child(_equip_head_l)
    v.add_child(head)
    v.add_child(UIStyle.divider(Color(0.4, 0.34, 0.24, 0.55), 1))
    _equip_box = UIStyle.vbox(5)
    v.add_child(_equip_box)
    v.add_child(UIStyle.spacer(2))
    var bh := UIStyle.hbox(6)
    bh.add_child(UIStyle.label("当前总加成", 20, UIStyle.C_GOLD_L))
    var sp2 := Control.new()
    sp2.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    bh.add_child(sp2)
    bh.add_child(UIStyle.label("九穴 · 装备 · 灵宝 · 修为", 12, UIStyle.C_DIM))
    v.add_child(bh)
    v.add_child(UIStyle.divider(Color(0.3, 0.28, 0.22, 0.45), 1))
    _bonus_grid = GridContainer.new()
    _bonus_grid.columns = 2
    _bonus_grid.add_theme_constant_override("h_separation", 10)
    _bonus_grid.add_theme_constant_override("v_separation", 2)
    _bonus_grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    v.add_child(_bonus_grid)
    var note := UIStyle.label("含九穴周天、装备、灵宝与修炼等级加成。", 13, UIStyle.C_DIM)
    note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    v.add_child(note)
    _hammer_box = UIStyle.vbox(0)
    v.add_child(_hammer_box)
    var fill := Control.new()
    fill.size_flags_vertical = Control.SIZE_EXPAND_FILL
    v.add_child(fill)
    var flow := UIStyle.label("选图纸 → 打造 → 背包点「装备」", 13, Color(0.66, 0.64, 0.55, 0.82), null, HORIZONTAL_ALIGNMENT_CENTER)
    flow.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    v.add_child(flow)


func _build_bag_panel() -> void:
    var res := _make_panel(Vector2(360, 96), Vector2(350, 616), "装备背包", "")
    var v := res["v"] as VBoxContainer
    _bag_head_l = res["right"] as Label
    _hint_l = UIStyle.label("", 14, UIStyle.C_MIST)
    _hint_l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    _hint_l.custom_minimum_size.y = 38
    v.add_child(_hint_l)
    _bag_scroll = ScrollContainer.new()
    _bag_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
    _bag_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
    _bag_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
    UIStyle.style_scroll(_bag_scroll)
    v.add_child(_bag_scroll)
    _bag_list = UIStyle.vbox(6)
    _bag_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    _bag_list.custom_minimum_size.x = 312
    _bag_scroll.add_child(_bag_list)


func _build_recipe_panel() -> void:
    var res := _make_panel(Vector2(720, 96), Vector2(540, 616), "百炼图谱", "")
    var v := res["v"] as VBoxContainer
    _recipe_head_l = res["right"] as Label
    var legend := UIStyle.label("材料数字为「现有 / 所需」，朱红为缺；品质随炉火浮动：凡品 → 绝品。", 14, UIStyle.C_DIM)
    legend.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    v.add_child(legend)
    _stock_flow = HFlowContainer.new()
    _stock_flow.add_theme_constant_override("h_separation", 10)
    _stock_flow.add_theme_constant_override("v_separation", 2)
    _stock_flow.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    v.add_child(_stock_flow)
    _recipe_scroll = ScrollContainer.new()
    _recipe_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
    _recipe_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
    _recipe_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
    UIStyle.style_scroll(_recipe_scroll)
    v.add_child(_recipe_scroll)
    _recipe_list = UIStyle.vbox(6)
    _recipe_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    _recipe_list.custom_minimum_size.x = 500
    _recipe_scroll.add_child(_recipe_list)


func _make_panel(pos: Vector2, sz: Vector2, title: String, right_text: String) -> Dictionary:
    var p := UIStyle.panel(12, Color(0.028, 0.042, 0.058, 0.93), Color(0.45, 0.38, 0.26, 0.85), 2)
    p.position = pos
    p.size = sz
    add_child(p)
    var v := UIStyle.vbox(5)
    p.add_child(v)
    var head := UIStyle.hbox(6)
    head.add_child(UIStyle.label(title, 23, UIStyle.C_GOLD_L))
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    head.add_child(sp)
    var rl := UIStyle.label(right_text, 15, UIStyle.C_MIST)
    head.add_child(rl)
    v.add_child(head)
    v.add_child(UIStyle.divider(Color(0.4, 0.34, 0.24, 0.55), 1))
    return {"v": v, "right": rl, "panel": p}


# ============================================================
# 小工具
# ============================================================

func _make_chip(icon_name: String, fallback_char: String, text: String, color: Color) -> Dictionary:
    var p := UIStyle.panel(7, Color(0.03, 0.045, 0.06, 0.84), Color(0.53, 0.44, 0.28, 0.6), 1, false)
    p.custom_minimum_size.y = 42
    var h := UIStyle.hbox(6)
    h.add_child(_icon_or_char(icon_name, fallback_char, color, 22))
    var l := UIStyle.label(text, 19, color)
    h.add_child(l)
    p.add_child(h)
    return {"panel": p, "label": l}


func _icon_or_char(ui_name: String, fallback_char: String, color: Color, px: float = 24.0) -> Control:
    var path := "res://assets/art/ui/%s.png" % ui_name
    if ResourceLoader.exists(path):
        return UIStyle.icon(path, px)
    var l := UIStyle.label(fallback_char, maxi(12, int(px * 0.72)), color, null, HORIZONTAL_ALIGNMENT_CENTER)
    l.custom_minimum_size = Vector2(px, px)
    l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
    return l


func _item_icon(art: String, glyph_name: String, accent: Color, px: float) -> Control:
    if art != "" and ResourceLoader.exists(art):
        var t := UIStyle.icon(art, px)
        t.custom_minimum_size = Vector2(px, px)
        return t
    var p := UIStyle.panel(0, Color(0.055, 0.075, 0.09, 0.9), Color(accent.r, accent.g, accent.b, 0.5), 1, false)
    p.custom_minimum_size = Vector2(px, px)
    p.mouse_filter = Control.MOUSE_FILTER_IGNORE
    var g := glyph_name.substr(0, 1)
    if g == "":
        g = "？"
    var l := UIStyle.label(g, maxi(10, int(px * 0.5)), accent, null, HORIZONTAL_ALIGNMENT_CENTER)
    l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
    p.add_child(l)
    return p


func _entry_by_uid(uid: String) -> Dictionary:
    for raw in GameState.get_equipment():
        var e: Dictionary = raw as Dictionary
        if str(e.get("uid", "")) == uid:
            return e
    return {}


func _equipped_slot_of(uid: String) -> String:
    if uid == "":
        return ""
    for slot in ExpansionData.SLOT_ORDER:
        if str(GameState.get_equipped_uid(str(slot))) == uid:
            return str(slot)
    return ""


func _owned_count(eid: String) -> int:
    var n := 0
    for raw in GameState.get_equipment():
        if str((raw as Dictionary).get("id", "")) == eid:
            n += 1
    return n


func _can_craft(e: Dictionary) -> bool:
    var rec: Dictionary = e.get("recipe", {})
    var mins: Dictionary = rec.get("minerals", {})
    return GameState.has_minerals(mins) and GameState.get_coins() >= int(rec.get("coins", 0))


func _craft_reason(e: Dictionary) -> String:
    var rec: Dictionary = e.get("recipe", {})
    var mins: Dictionary = rec.get("minerals", {})
    var miss := PackedStringArray()
    for mid in mins:
        var have := GameState.get_mineral_count(str(mid))
        var need := int(mins[mid])
        if have < need:
            miss.append("%s×%d" % [str(ExpansionData.get_mineral(str(mid)).get("name", mid)), need - have])
    var cost := int(rec.get("coins", 0))
    if GameState.get_coins() < cost:
        miss.append("银两×%d" % (cost - GameState.get_coins()))
    if miss.is_empty():
        return "矿料与银两齐备，可以开炉打造"
    return "尚缺：" + "、".join(miss)


# ============================================================
# 刷新（全部基于 GameState 实时状态，可随时调用）
# ============================================================

func _refresh_all() -> void:
    if _equip_box == null:
        return
    _refresh_queued = false
    _coin_l.text = "银两 %d" % GameState.get_coins()
    _fate_l.text = "机缘 %d" % GameState.get_fate()
    var bag_pos := _bag_scroll.scroll_vertical if _bag_scroll != null else 0
    var rec_pos := _recipe_scroll.scroll_vertical if _recipe_scroll != null else 0
    _refresh_equip()
    _refresh_bonuses()
    _refresh_hammer()
    _refresh_bag()
    _refresh_stock()
    _refresh_recipes()
    if bag_pos > 0:
        _restore_scroll(_bag_scroll, bag_pos)
    if rec_pos > 0:
        _restore_scroll(_recipe_scroll, rec_pos)


func _refresh_equip() -> void:
    UIStyle.clean(_equip_box)
    var equipped_n := 0
    for slot in ExpansionData.SLOT_ORDER:
        if str(GameState.get_equipped_uid(str(slot))) != "":
            equipped_n += 1
        _equip_box.add_child(_slot_card(str(slot)))
    _equip_head_l.text = "已装备 %d / 3" % equipped_n


func _slot_card(slot: String) -> PanelContainer:
    var uid := str(GameState.get_equipped_uid(slot))
    var card := UIStyle.panel(7, Color(0.034, 0.05, 0.066, 0.92), Color(0.36, 0.33, 0.26, 0.68), 1, false)
    card.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    var h := UIStyle.hbox(6)
    card.add_child(h)
    if uid == "":
        var empty_icon := UIStyle.panel(0, Color(0.05, 0.065, 0.08, 0.8), Color(0.3, 0.3, 0.26, 0.45), 1, false)
        empty_icon.custom_minimum_size = Vector2(44, 44)
        var el := UIStyle.label(str(SLOT_EMPTY_GLYPH.get(slot, "空")), 20, Color(0.55, 0.56, 0.5, 0.72), null, HORIZONTAL_ALIGNMENT_CENTER)
        el.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
        empty_icon.add_child(el)
        h.add_child(empty_icon)
        var ev := UIStyle.vbox(0)
        ev.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        ev.alignment = BoxContainer.ALIGNMENT_CENTER
        ev.add_child(UIStyle.label("%s · 未装备" % ExpansionData.slot_name(slot), 18, UIStyle.C_MIST))
        ev.add_child(UIStyle.label("尚虚位以待", 13, UIStyle.C_DIM))
        h.add_child(ev)
        return card
    var entry := _entry_by_uid(uid)
    var eid := str(entry.get("id", ""))
    var q := clampi(int(entry.get("quality", 0)), 0, 3)
    var e: Dictionary = ExpansionData.get_equipment(eid)
    if e.is_empty():
        h.add_child(UIStyle.label("%s · 数据异常" % ExpansionData.slot_name(slot), 17, UIStyle.C_CINNABAR_L))
        return card
    h.add_child(_item_icon(str(e.get("art", "")), str(e.get("name", "")), UIStyle.rarity_color(int(e.get("rarity", 0))), 44))
    var v := UIStyle.vbox(0)
    v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    h.add_child(v)
    var nr := UIStyle.hbox(4)
    nr.add_child(UIStyle.label(str(e.get("name", "")), 19, UIStyle.quality_color(q)))
    nr.add_child(UIStyle.label(str(GameData.QUALITY_NAMES[q]), 13, UIStyle.quality_color(q)))
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    nr.add_child(sp)
    nr.add_child(UIStyle.label(ExpansionData.slot_name(slot), 12, UIStyle.C_DIM))
    v.add_child(nr)
    var bl := UIStyle.label(ExpansionData.bonus_text(ExpansionData.equipment_bonuses(eid, q)), 14, UIStyle.C_JADE_L)
    bl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    v.add_child(bl)
    var un := UIStyle.button("卸下", "ghost", 15, 44)
    un.tooltip_text = "卸下此装备；装备仍留在背包中。"
    un.pressed.connect(_unequip_click.bind(slot))
    h.add_child(un)
    card.tooltip_text = "%s\n「%s」" % [str(e.get("desc", "")), str(e.get("flavor", ""))]
    return card


func _refresh_bonuses() -> void:
    UIStyle.clean(_bonus_grid)
    var bonuses: Dictionary = GameState.get_battle_bonuses()
    for raw_key in ExpansionData.BONUS_ORDER:
        var key := str(raw_key)
        var val := int(bonuses.get(key, 0))
        var cell := UIStyle.hbox(4)
        cell.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        cell.mouse_filter = Control.MOUSE_FILTER_PASS
        cell.add_child(UIStyle.label(ExpansionData.bonus_name(key), 15, UIStyle.C_BONE if val > 0 else UIStyle.C_DIM))
        var sp := Control.new()
        sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        cell.add_child(sp)
        cell.add_child(UIStyle.label(("+%d" % val) if val > 0 else "0", 16, UIStyle.C_GOLD_L if val > 0 else UIStyle.C_DIM))
        _bonus_grid.add_child(cell)
    _bonus_grid.tooltip_text = "总加成 = 九穴周天 + 已装备装备 + 灵宝 + 修炼等级加成"


func _refresh_hammer() -> void:
    UIStyle.clean(_hammer_box)
    var has_hammer := GameState.has_tool("tool_hammer")
    var tool: Dictionary = ExpansionData.get_tool("tool_hammer")
    var p := UIStyle.panel(7, Color(0.045, 0.06, 0.075, 0.9), Color(0.42, 0.5, 0.35, 0.7) if has_hammer else Color(0.45, 0.4, 0.28, 0.65), 1, false)
    p.tooltip_text = str(tool.get("desc", ""))
    var h := UIStyle.hbox(6)
    p.add_child(h)
    h.add_child(_item_icon(str(tool.get("art", "")), "锤", UIStyle.C_GOLD_L, 34))
    var v := UIStyle.vbox(0)
    v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    h.add_child(v)
    v.add_child(UIStyle.label("百炼锤 · 已备" if has_hammer else "百炼锤 · 未得", 16, UIStyle.C_JADE_L if has_hammer else UIStyle.C_GOLD_L))
    var d := UIStyle.label("打造时上品与绝品率 +10%，已生效。" if has_hammer else "上品与绝品率 +10%；商肆「百工器具」有售。", 13, UIStyle.C_MIST)
    d.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    v.add_child(d)
    _hammer_box.add_child(p)


func _refresh_bag() -> void:
    var eqs: Array = GameState.get_equipment()
    var equipped_n := 0
    for slot in ExpansionData.SLOT_ORDER:
        if str(GameState.get_equipped_uid(str(slot))) != "":
            equipped_n += 1
    _bag_head_l.text = "共 %d 件 · 已装备 %d" % [eqs.size(), equipped_n]
    if _notice != "":
        _hint_l.text = _notice
        _hint_l.add_theme_color_override("font_color", UIStyle.C_CINNABAR_L if _notice_kind == "warn" else UIStyle.C_GOLD_L)
    else:
        _hint_l.text = "点「装备」即可佩上；同槽新器会替换旧器，旧器仍留背包。"
        _hint_l.add_theme_color_override("font_color", UIStyle.C_MIST)
    UIStyle.clean(_bag_list)
    if eqs.is_empty():
        var empty := UIStyle.vbox(6)
        empty.alignment = BoxContainer.ALIGNMENT_CENTER
        empty.custom_minimum_size = Vector2(0, 260)
        empty.add_child(UIStyle.brush("背包尚空", 40, Color(0.62, 0.57, 0.45, 0.85), HORIZONTAL_ALIGNMENT_CENTER))
        var tips := UIStyle.label("去右侧择一张图纸，开炉打造你的第一件神兵。\n备齐矿物与银两，点「打造」即可。", 16, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER, false, true)
        tips.custom_minimum_size.x = 280
        empty.add_child(tips)
        _bag_list.add_child(empty)
        return
    for entry in _ordered_equipment(eqs):
        _bag_list.add_child(_bag_card(entry as Dictionary))


func _ordered_equipment(eqs: Array) -> Array:
    var out: Array = []
    var used: Dictionary = {}
    for slot in ExpansionData.SLOT_ORDER:
        var uid := str(GameState.get_equipped_uid(str(slot)))
        if uid == "":
            continue
        for raw in eqs:
            var e: Dictionary = raw as Dictionary
            if str(e.get("uid", "")) == uid:
                out.append(e)
                used[uid] = true
                break
    var rest: Array = []
    for raw in eqs:
        var e2: Dictionary = raw as Dictionary
        if not used.has(str(e2.get("uid", ""))):
            rest.append(e2)
    rest.sort_custom(func(a, b): return str((a as Dictionary).get("uid", "")) > str((b as Dictionary).get("uid", "")))
    for e3 in rest:
        out.append(e3)
    return out


func _bag_card(entry: Dictionary) -> PanelContainer:
    var eid := str(entry.get("id", ""))
    var uid := str(entry.get("uid", ""))
    var q := clampi(int(entry.get("quality", 0)), 0, 3)
    var e: Dictionary = ExpansionData.get_equipment(eid)
    var slot := _equipped_slot_of(uid)
    var is_eq := slot != ""
    var border := Color(0.3, 0.3, 0.26, 0.55)
    if is_eq:
        border = Color(0.52, 0.43, 0.27, 0.9)
    if uid == _last_craft_uid:
        border = UIStyle.C_GOLD
    var card := UIStyle.panel(7, Color(0.034, 0.049, 0.065, 0.93), border, 1, false)
    card.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    var h := UIStyle.hbox(6)
    card.add_child(h)
    h.add_child(_item_icon(str(e.get("art", "")), str(e.get("name", "")), UIStyle.rarity_color(int(e.get("rarity", 0))), 46))
    var v := UIStyle.vbox(0)
    v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    h.add_child(v)
    var nr := UIStyle.hbox(5)
    nr.add_child(UIStyle.label(str(e.get("name", "")), 19, UIStyle.quality_color(q)))
    nr.add_child(UIStyle.label(str(GameData.QUALITY_NAMES[q]), 13, UIStyle.quality_color(q)))
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    nr.add_child(sp)
    nr.add_child(UIStyle.label(ExpansionData.slot_name(str(e.get("slot", ""))), 12, UIStyle.C_DIM))
    v.add_child(nr)
    var bl := UIStyle.label(ExpansionData.bonus_text(ExpansionData.equipment_bonuses(eid, q)), 14, UIStyle.C_JADE_L)
    bl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    v.add_child(bl)
    if is_eq:
        var rv := UIStyle.vbox(2)
        rv.alignment = BoxContainer.ALIGNMENT_CENTER
        rv.add_child(UIStyle.label("已装备", 13, UIStyle.C_GOLD_L))
        var un := UIStyle.button("卸下", "ghost", 15, 44)
        un.pressed.connect(_unequip_click.bind(slot))
        rv.add_child(un)
        h.add_child(rv)
    else:
        var eb := UIStyle.button("装备", "jade", 16, 52)
        eb.tooltip_text = "佩戴此装备（同槽已有装备时自动替换）"
        eb.pressed.connect(_equip_click.bind(uid))
        h.add_child(eb)
    card.tooltip_text = "%s\n「%s」" % [str(e.get("desc", "")), str(e.get("flavor", ""))]
    return card


func _refresh_stock() -> void:
    UIStyle.clean(_stock_flow)
    _stock_flow.add_child(UIStyle.label("库房", 14, UIStyle.C_GOLD))
    for raw_mid in ExpansionData.MINERAL_ORDER:
        var mid := str(raw_mid)
        var m: Dictionary = ExpansionData.get_mineral(mid)
        var n := GameState.get_mineral_count(mid)
        var h := UIStyle.hbox(3)
        h.add_child(_item_icon(str(m.get("art", "")), str(m.get("name", "")), UIStyle.rarity_color(int(m.get("rarity", 0))), 18))
        h.add_child(UIStyle.label("%s %d" % [str(m.get("name", mid)), n], 14, UIStyle.C_BONE if n > 0 else UIStyle.C_DIM))
        _stock_flow.add_child(h)


func _refresh_recipes() -> void:
    UIStyle.clean(_recipe_list)
    for raw_eid in ExpansionData.EQUIPMENT_ORDER:
        _recipe_list.add_child(_recipe_card(str(raw_eid)))
    var crafted := int(GameState.get_stats().get("crafted", 0))
    _recipe_head_l.text = "八式神兵 · 已打造 %d 件" % crafted


func _material_chip(mid: String, need: int) -> HBoxContainer:
    var have := GameState.get_mineral_count(mid)
    var m: Dictionary = ExpansionData.get_mineral(mid)
    var h := UIStyle.hbox(3)
    h.add_child(_item_icon(str(m.get("art", "")), str(m.get("name", "")), UIStyle.rarity_color(int(m.get("rarity", 0))), 16))
    h.add_child(UIStyle.label("%s %d/%d" % [str(m.get("name", mid)), have, need], 14, UIStyle.C_JADE_L if have >= need else UIStyle.C_CINNABAR_L))
    h.tooltip_text = "%s · 现有 %d / 所需 %d" % [str(m.get("name", mid)), have, need]
    h.mouse_filter = Control.MOUSE_FILTER_PASS
    return h


func _coin_chip(need: int) -> HBoxContainer:
    var have := GameState.get_coins()
    var h := UIStyle.hbox(3)
    h.add_child(_icon_or_char("coin", "银", UIStyle.C_GOLD_L, 16))
    h.add_child(UIStyle.label("银两 %d/%d" % [have, need], 14, UIStyle.C_JADE_L if have >= need else UIStyle.C_CINNABAR_L))
    h.tooltip_text = "现有 %d / 所需 %d 银两" % [have, need]
    h.mouse_filter = Control.MOUSE_FILTER_PASS
    return h


func _recipe_card(eid: String) -> PanelContainer:
    var e: Dictionary = ExpansionData.get_equipment(eid)
    var rec: Dictionary = e.get("recipe", {})
    var mins: Dictionary = rec.get("minerals", {})
    var cost := int(rec.get("coins", 0))
    var rarity := int(e.get("rarity", 0))
    var afford := _can_craft(e)
    var card := UIStyle.panel(8, Color(0.033, 0.048, 0.064, 0.92), Color(0.36, 0.33, 0.26, 0.65) if afford else Color(0.3, 0.29, 0.26, 0.45), 1, false)
    card.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    var v := UIStyle.vbox(2)
    card.add_child(v)
    var top := UIStyle.hbox(6)
    top.add_child(_item_icon(str(e.get("art", "")), str(e.get("name", "")), UIStyle.rarity_color(rarity), 32))
    top.add_child(UIStyle.label(str(e.get("name", "")), 21, UIStyle.C_PARCH))
    top.add_child(UIStyle.label("%s · %s" % [ExpansionData.slot_name(str(e.get("slot", ""))), str(GameData.RARITY_NAMES[clampi(rarity, 0, 3)])], 14, UIStyle.rarity_color(rarity)))
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    top.add_child(sp)
    var owned := _owned_count(eid)
    if owned > 0:
        top.add_child(UIStyle.label("已藏 %d" % owned, 14, UIStyle.C_GOLD))
    var btn := UIStyle.button("打 造", "primary" if afford else "secondary", 17, 74)
    btn.disabled = not afford
    btn.tooltip_text = _craft_reason(e)
    btn.pressed.connect(_craft_click.bind(eid))
    top.add_child(btn)
    v.add_child(top)
    var er := UIStyle.hbox(6)
    er.add_child(UIStyle.label("基础属性：" + ExpansionData.bonus_text(ExpansionData.equipment_bonuses(eid, 0)), 15, UIStyle.C_JADE_L))
    var sp2 := Control.new()
    sp2.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    er.add_child(sp2)
    er.add_child(UIStyle.label("品质浮动 凡→绝", 13, UIStyle.C_DIM))
    v.add_child(er)
    var mf := HFlowContainer.new()
    mf.add_theme_constant_override("h_separation", 10)
    mf.add_theme_constant_override("v_separation", 2)
    mf.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    for raw_mid in mins:
        mf.add_child(_material_chip(str(raw_mid), int(mins[raw_mid])))
    mf.add_child(_coin_chip(cost))
    v.add_child(mf)
    card.tooltip_text = "%s\n「%s」\n品质倍率：凡×1.0 / 良×1.25 / 上×1.5 / 绝×1.8" % [str(e.get("desc", "")), str(e.get("flavor", ""))]
    return card


# ============================================================
# 操作（同时是 QA 入口；不依赖按钮 disabled 状态）
# ============================================================

func _craft_click(equip_id: String) -> Dictionary:
    var res: Dictionary = GameState.craft_equipment(equip_id)
    _last_craft = res
    if bool(res.get("ok", false)):
        var entry: Dictionary = res.get("entry", {})
        _last_craft_uid = str(entry.get("uid", ""))
        var e: Dictionary = ExpansionData.get_equipment(equip_id)
        var q := clampi(int(res.get("quality", 0)), 0, 3)
        var fg := int(res.get("fate_gain", 0))
        _notice = "新得【%s】· %s · %s · 机缘 +%d" % [str(e.get("name", equip_id)), str(GameData.QUALITY_NAMES[q]), ExpansionData.bonus_text(ExpansionData.equipment_bonuses(equip_id, q)), fg]
        _notice_kind = "info"
        app.toast(str(res.get("line", "打造成功")), "success", 1.8)
        Audio.play_sfx("unlock")
    else:
        _notice = "打造未成：%s" % str(res.get("error", "条件不足"))
        _notice_kind = "warn"
        app.toast("打造未成：%s" % str(res.get("error", "条件不足")), "warn", 1.8)
        Audio.play_sfx("error")
    _refresh_all()
    return res


func _equip_click(uid: String) -> Dictionary:
    var res: Dictionary = GameState.equip_equipment(uid)
    if bool(res.get("ok", false)):
        _notice = "已装备【%s】（%s）；属性已计入当前总加成。" % [str(res.get("name", "")), ExpansionData.slot_name(str(res.get("slot", "")))]
        _notice_kind = "info"
        app.toast("已装备【%s】" % str(res.get("name", "")), "success", 1.5)
        Audio.play_sfx("ui_click")
    else:
        _notice = "换上失败：%s" % str(res.get("error", "未知原因"))
        _notice_kind = "warn"
        app.toast(_notice, "warn", 1.5)
        Audio.play_sfx("error")
    _refresh_all()
    return res


func _unequip_click(slot: String) -> Dictionary:
    var res: Dictionary = GameState.unequip_slot(slot)
    if bool(res.get("ok", false)):
        _notice = "已卸下%s；该装备仍留在背包中。" % ExpansionData.slot_name(slot)
        _notice_kind = "info"
        app.toast("已卸下%s" % ExpansionData.slot_name(slot), "success", 1.4)
        Audio.play_sfx("ui_back")
    else:
        _notice = "卸下失败：%s" % str(res.get("error", "未知原因"))
        _notice_kind = "warn"
        app.toast(_notice, "warn", 1.4)
        Audio.play_sfx("error")
    _refresh_all()
    return res


func _go_shop() -> void:
    app.show_screen("shop", {"tab": "tools"})


func _show_guide() -> void:
    var p := UIStyle.panel(26, Color(0.04, 0.056, 0.078, 0.985), UIStyle.C_GOLD_D, 2)
    p.custom_minimum_size = Vector2(760, 0)
    var v := UIStyle.vbox(8)
    p.add_child(v)
    v.add_child(UIStyle.brush("百炼工坊 · 入门指引", 44, UIStyle.C_GOLD_L))
    v.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 2))
    for t in [
        "一、看图：右侧「百炼图谱」列着八式神兵的所需矿物与银两；数字写作「现有 / 所需」，朱红即不足，可先去「江湖商肆」补齐。",
        "二、开炉：材料齐备后点「打造」。消耗所列矿物与银两，得品质随机的装备（凡品→绝品，品质越高属性越强），并添机缘 3～9。",
        "三、百炼锤：商肆「百工器具」有售。持有后打造时上品与绝品率 +10%，左下方会提示是否生效。",
        "四、披挂：成器收入「装备背包」，点「装备」佩上。兵器、护甲、佩饰各一槽；同槽新器替换旧器，旧器仍在背包。",
        "五、总加成：左侧「当前总加成」合计九穴周天、已装备、灵宝与修炼等级的全部战斗加成。"
    ]:
        var l := UIStyle.label(t, 20, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
        l.custom_minimum_size.x = 700
        v.add_child(l)
    var row := UIStyle.hbox(10)
    row.alignment = BoxContainer.ALIGNMENT_END
    var go := UIStyle.button("去商肆看百炼锤", "secondary", 20, 200)
    go.pressed.connect(func():
        app.close_modal(false)
        app.show_screen("shop", {"tab": "tools"})
    )
    row.add_child(go)
    var ok := UIStyle.button("知道了", "primary", 21, 150)
    ok.pressed.connect(func(): app.close_modal())
    row.add_child(ok)
    v.add_child(row)
    app.open_modal(p)


# ============================================================
# 外部状态变化 / 滚动保持
# ============================================================

func _on_state_changed() -> void:
    if _refresh_queued:
        return
    _refresh_queued = true
    call_deferred("_deferred_refresh")


func _deferred_refresh() -> void:
    if not _refresh_queued:
        return
    _refresh_queued = false
    if is_inside_tree() and _equip_box != null:
        _refresh_all()


func _restore_scroll(s: ScrollContainer, value: int) -> void:
    if s == null or value <= 0:
        return
    await get_tree().process_frame
    await get_tree().process_frame
    if is_instance_valid(s) and s.is_inside_tree():
        s.scroll_vertical = value
