extends Control

## v1.1 江湖商肆 — 五类货架 / 算盘九折 / 购买 / 出售 / 已拥有装扮换装。
## 只调用 GameState / ExpansionData 公开 API，不直接改动全局数据。
## QA 入口：_select_tab(tab_id)；_buy_click(sku) -> Dictionary；
##          _sell_click(kind, ref_id, uid="") -> Dictionary；_equip_cosmetic_click(cid) -> Dictionary；
##          _set_sell_filter(filter)；_refresh_all()；_show_guide()。
## tab_id：materials | tools | equipment | cosmetics | decor | sell

var app: Control
var screen_params: Dictionary = {}

const BG := "res://assets/art/backgrounds/shop.png"
const BG_FALLBACK := "res://assets/art/backgrounds/hub.png"
const TAB_ORDER := ["materials", "tools", "equipment", "cosmetics", "decor"]
const SELL_FILTERS := [["all", "全部"], ["ingredient", "药材"], ["mineral", "矿物"], ["equipment", "装备"]]

var _tab: String = "materials"
var _sell_filter: String = "all"
var _coin_l: Label
var _fate_l: Label
var _tab_row: HBoxContainer
var _sub_l: Label
var _discount_l: Label
var _content_v: VBoxContainer
var _shop_grid: GridContainer = null
var _shop_scroll: ScrollContainer = null
var _sell_grid: GridContainer = null
var _sell_scroll: ScrollContainer = null
var _last_action: Dictionary = {}
var _refresh_queued: bool = false


func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    var t := str(screen_params.get("tab", ""))
    if t == "sell" or TAB_ORDER.has(t):
        _tab = t
    UIStyle.add_bg(self, BG if ResourceLoader.exists(BG) else BG_FALLBACK, 0.5)
    UIStyle.add_ambient(self, "dust", 14)
    _build()
    if not GameState.state_changed.is_connected(_on_state_changed):
        GameState.state_changed.connect(_on_state_changed)
    _rebuild_tabs()
    _build_content()
    _refresh_header()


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
    var title := UIStyle.brush("江湖商肆", 56, UIStyle.C_GOLD_L)
    title.position = Vector2(172, 0)
    title.size = Vector2(280, 62)
    add_child(title)
    var sub := UIStyle.label("五类奇货 · 银两机缘 · 算珠一响，黄金万两", 18, UIStyle.C_MIST)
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
    var guide := UIStyle.button("商肆规矩", "ghost", 19, 96)
    guide.pressed.connect(_show_guide)
    tr.add_child(guide)

    _tab_row = UIStyle.hbox(8)
    _tab_row.position = Vector2(20, 94)
    _tab_row.size = Vector2(1240, 48)
    add_child(_tab_row)

    var hr := UIStyle.hbox(8)
    hr.position = Vector2(24, 145)
    hr.size = Vector2(1232, 26)
    add_child(hr)
    _sub_l = UIStyle.label("", 17, UIStyle.C_MIST)
    _sub_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    _sub_l.size_flags_vertical = Control.SIZE_SHRINK_CENTER
    hr.add_child(_sub_l)
    _discount_l = UIStyle.label("", 14, UIStyle.C_GOLD)
    _discount_l.size_flags_vertical = Control.SIZE_SHRINK_CENTER
    _discount_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    hr.add_child(_discount_l)

    var cp := UIStyle.panel(10, Color(0.028, 0.042, 0.058, 0.91), Color(0.45, 0.38, 0.26, 0.85), 2)
    cp.position = Vector2(20, 176)
    cp.size = Vector2(1240, 536)
    add_child(cp)
    _content_v = UIStyle.vbox(5)
    cp.add_child(_content_v)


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


# ============================================================
# 页签 / 内容
# ============================================================

func _category(cat_id: String) -> Dictionary:
    for raw in ExpansionData.shop_categories():
        var c: Dictionary = raw as Dictionary
        if str(c.get("id", "")) == cat_id:
            return c
    return {}


func _category_count(cat_id: String) -> int:
    var n := 0
    for raw in ExpansionData.shop_items():
        if str((raw as Dictionary).get("category", "")) == cat_id:
            n += 1
    return n


func _sellable_total() -> int:
    var n := 0
    for raw_iid in GameData.INGREDIENT_ORDER:
        n += GameState.get_ingredient_count(str(raw_iid))
    for raw_mid in ExpansionData.MINERAL_ORDER:
        n += GameState.get_mineral_count(str(raw_mid))
    n += GameState.get_equipment().size()
    return n


func _rebuild_tabs() -> void:
    UIStyle.clean(_tab_row)
    for raw_cid in TAB_ORDER:
        var cid := str(raw_cid)
        var info := _category(cid)
        var b := UIStyle.button(str(info.get("name", cid)), "primary" if _tab == cid else "secondary", 21, 0)
        b.custom_minimum_size.x = 199
        b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        b.pressed.connect(_select_tab.bind(cid))
        _tab_row.add_child(b)
    var sb := UIStyle.button("出 售", "primary" if _tab == "sell" else "secondary", 21, 0)
    sb.custom_minimum_size.x = 199
    sb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    sb.pressed.connect(_select_tab.bind("sell"))
    _tab_row.add_child(sb)


func _select_tab(tab_id: String) -> void:
    if tab_id != "sell" and not TAB_ORDER.has(tab_id):
        return
    _tab = tab_id
    if tab_id == "sell":
        _sell_filter = "all"
    Audio.play_sfx("ui_click")
    _rebuild_tabs()
    _build_content()
    _refresh_header()


func _set_sell_filter(filter_id: String) -> void:
    var valid := false
    for spec in SELL_FILTERS:
        if str(spec[0]) == filter_id:
            valid = true
    if not valid:
        return
    _sell_filter = filter_id
    Audio.play_sfx("ui_click")
    _build_content()
    _refresh_header()


func _build_content() -> void:
    if _content_v == null:
        return
    UIStyle.clean(_content_v)
    _shop_grid = null
    _shop_scroll = null
    _sell_grid = null
    _sell_scroll = null
    if _tab == "sell":
        _build_sell_content()
    else:
        _build_shop_content()


func _build_shop_content() -> void:
    _shop_scroll = ScrollContainer.new()
    _shop_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
    _shop_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
    _shop_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
    UIStyle.style_scroll(_shop_scroll)
    _content_v.add_child(_shop_scroll)
    _shop_grid = GridContainer.new()
    _shop_grid.columns = 4
    _shop_grid.add_theme_constant_override("h_separation", 10)
    _shop_grid.add_theme_constant_override("v_separation", 10)
    _shop_grid.custom_minimum_size.x = 1200
    _shop_grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    _shop_scroll.add_child(_shop_grid)
    for raw in ExpansionData.shop_items():
        var item: Dictionary = raw as Dictionary
        if str(item.get("category", "")) == _tab:
            _shop_grid.add_child(_shop_card(item))


func _build_sell_content() -> void:
    var fr := UIStyle.hbox(8)
    for spec in SELL_FILTERS:
        var fid := str(spec[0])
        var fb := UIStyle.button(str(spec[1]), "primary" if _sell_filter == fid else "secondary", 18, 86)
        fb.pressed.connect(_set_sell_filter.bind(fid))
        fr.add_child(fb)
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    fr.add_child(sp)
    fr.add_child(UIStyle.label("每笔出售另得机缘 +1 · 正佩戴的装备售出后会自动卸下", 14, UIStyle.C_DIM))
    _content_v.add_child(fr)
    var entries := _sellable_entries()
    if entries.is_empty():
        var empty := UIStyle.label("没有可以出售的物件。行囊空空，先去货架逛逛吧。", 20, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_CENTER)
        empty.size_flags_vertical = Control.SIZE_EXPAND_FILL
        empty.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
        _content_v.add_child(empty)
        return
    _sell_scroll = ScrollContainer.new()
    _sell_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
    _sell_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
    _sell_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
    UIStyle.style_scroll(_sell_scroll)
    _content_v.add_child(_sell_scroll)
    _sell_grid = GridContainer.new()
    _sell_grid.columns = 2
    _sell_grid.add_theme_constant_override("h_separation", 10)
    _sell_grid.add_theme_constant_override("v_separation", 8)
    _sell_grid.custom_minimum_size.x = 1200
    _sell_grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    _sell_scroll.add_child(_sell_grid)
    for raw in entries:
        _sell_grid.add_child(_sell_card(raw as Dictionary))


func _refresh_header() -> void:
    _coin_l.text = "银两 %d" % GameState.get_coins()
    _fate_l.text = "机缘 %d" % GameState.get_fate()
    var ledger := GameState.has_tool("tool_ledger")
    if ledger:
        _discount_l.text = "商贾算盘已生效 · 买入 -10% / 出售 +10%"
        _discount_l.add_theme_color_override("font_color", UIStyle.C_JADE_L)
    else:
        _discount_l.text = "尚无商贾算盘 · 购得后买入 -10%、出售 +10%（见「百工器具」）"
        _discount_l.add_theme_color_override("font_color", UIStyle.C_GOLD)
    if _tab == "sell":
        _sub_l.text = "出售行囊 · 药材、矿物与装备皆可换银两（共 %d 件可售）" % _sellable_total()
    else:
        var info := _category(_tab)
        _sub_l.text = "「%s」%s · 共 %d 件" % [str(info.get("name", _tab)), str(info.get("desc", "")), _category_count(_tab)]
    _sub_l.add_theme_color_override("font_color", UIStyle.C_MIST)


# ============================================================
# 货架卡片
# ============================================================

func _owned_count(item: Dictionary) -> int:
    match str(item.get("kind", "")):
        "ingredient":
            return GameState.get_ingredient_count(str(item.get("ref", "")))
        "mineral":
            return GameState.get_mineral_count(str(item.get("ref", "")))
        "tool":
            return 1 if GameState.has_tool(str(item.get("ref", ""))) else 0
        "cosmetic":
            return 1 if GameState.get_cosmetics().has(str(item.get("ref", ""))) else 0
        "decor":
            return 1 if GameState.get_decor().has(str(item.get("ref", ""))) else 0
    return 0


func _item_accent(item: Dictionary) -> Color:
    match str(item.get("kind", "")):
        "ingredient":
            var ing: Dictionary = GameData.get_ingredient(str(item.get("ref", "")))
            return Color.from_string(str(ing.get("color", "#d9d2bd")), UIStyle.C_GOLD_L)
        "mineral":
            return UIStyle.rarity_color(int(ExpansionData.get_mineral(str(item.get("ref", ""))).get("rarity", 0)))
        "cosmetic":
            return Color.from_string(str(item.get("color", "#d9d2bd")), UIStyle.C_GOLD_L)
        "chest":
            return UIStyle.rarity_color(clampi(int(item.get("tier", 0)) + 1, 0, 3))
        "tool":
            return UIStyle.C_GOLD_L
    return UIStyle.C_BONE


func _shop_sub_text(item: Dictionary, owned: int, cos_equipped: bool) -> String:
    match str(item.get("kind", "")):
        "ingredient":
            return "药材 · 持有 %d" % owned
        "mineral":
            return "矿物 · 持有 %d" % owned
        "tool":
            return "工具 · 已拥有" if owned > 0 else "工具 · 永久生效"
        "chest":
            return "宝匣 · 随机神兵"
        "cosmetic":
            return "装扮 · %s" % ExpansionData.cosmetic_slot_name(str(item.get("slot", "")))
        "decor":
            return "陈设 · 已拥有" if owned > 0 else "陈设 · 洞府雅物"
    return ""


func _shop_card(item: Dictionary) -> PanelContainer:
    var sku := str(item.get("sku", ""))
    var kind := str(item.get("kind", ""))
    var ref := str(item.get("ref", ""))
    var item_name := str(item.get("name", ""))
    var desc := str(item.get("desc", ""))
    var art := str(item.get("art", ""))
    var once := bool(item.get("once", false))
    var price := GameState.get_shop_price(sku)
    var base_price := int(item.get("price", 0))
    var coins := GameState.get_coins()
    var owned := _owned_count(item)
    var is_cos := kind == "cosmetic"
    var cos_slot := str(item.get("slot", ""))
    var cos_equipped := is_cos and GameState.get_equipped_cosmetic(cos_slot) == ref
    var accent := _item_accent(item)
    var card := UIStyle.panel(9, Color(0.033, 0.048, 0.064, 0.93), Color(0.34, 0.32, 0.27, 0.62), 1, false)
    card.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    card.custom_minimum_size = Vector2(288, 148)
    var v := UIStyle.vbox(2)
    card.add_child(v)
    var top := UIStyle.hbox(6)
    top.add_child(_item_icon(art, item_name, accent, 48))
    var tv := UIStyle.vbox(0)
    tv.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    var nm := UIStyle.label(item_name, 18, UIStyle.C_PARCH)
    nm.clip_text = true
    nm.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
    tv.add_child(nm)
    tv.add_child(UIStyle.label(_shop_sub_text(item, owned, cos_equipped), 13, UIStyle.C_DIM))
    top.add_child(tv)
    var pv := UIStyle.vbox(0)
    pv.alignment = BoxContainer.ALIGNMENT_CENTER
    pv.custom_minimum_size.x = 64
    var pl := UIStyle.label("%d 银两" % price, 17, UIStyle.C_GOLD_L if coins >= price else UIStyle.C_CINNABAR_L)
    pl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    pv.add_child(pl)
    if price < base_price:
        var ol := UIStyle.label("原价 %d" % base_price, 12, UIStyle.C_DIM)
        ol.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
        pv.add_child(ol)
    top.add_child(pv)
    v.add_child(top)
    var dl := UIStyle.label(desc, 14, UIStyle.C_BONE)
    dl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    dl.custom_minimum_size.y = 38
    dl.max_lines_visible = 2
    dl.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
    v.add_child(dl)
    v.add_child(_shop_bottom_row(item, owned, price, coins, cos_equipped))
    return card


func _shop_bottom_row(item: Dictionary, owned: int, price: int, coins: int, cos_equipped: bool) -> HBoxContainer:
    var kind := str(item.get("kind", ""))
    var sku := str(item.get("sku", ""))
    var ref := str(item.get("ref", ""))
    var once := bool(item.get("once", false))
    var is_cos := kind == "cosmetic"
    var row := UIStyle.hbox(5)
    var state := ""
    var state_col := UIStyle.C_DIM
    if kind == "ingredient" or kind == "mineral":
        state = "持有 %d" % owned
        state_col = UIStyle.C_MIST
    elif is_cos and owned > 0:
        state = "已装备" if cos_equipped else "已拥有 · 可换装"
        state_col = UIStyle.C_JADE_L if cos_equipped else UIStyle.C_GOLD
    elif once and owned > 0:
        state = "已拥有"
        state_col = UIStyle.C_MIST
    elif kind == "chest":
        state = "开匣即得"
        state_col = UIStyle.C_MIST
    if coins < price and not (is_cos and owned > 0) and not (once and owned > 0):
        state = "还差 %d 银两" % (price - coins)
        state_col = UIStyle.C_CINNABAR_L
    var sl := UIStyle.label(state, 13, state_col)
    sl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    sl.clip_text = true
    row.add_child(sl)
    if is_cos and owned > 0:
        if cos_equipped:
            var eb := UIStyle.button("已装备", "secondary", 16, 76)
            eb.disabled = true
            row.add_child(eb)
        else:
            var eb2 := UIStyle.button("装备", "jade", 16, 76)
            eb2.tooltip_text = "换上这件已拥有的装扮"
            eb2.pressed.connect(_equip_cosmetic_click.bind(ref))
            row.add_child(eb2)
    elif once and owned > 0:
        var ob := UIStyle.button("已拥有", "secondary", 16, 76)
        ob.disabled = true
        row.add_child(ob)
    elif coins < price:
        var nb := UIStyle.button("余额不足", "secondary", 16, 76)
        nb.disabled = true
        nb.tooltip_text = "还差 %d 银两" % (price - coins)
        row.add_child(nb)
    else:
        var bb := UIStyle.button("开匣" if kind == "chest" else "购买", "primary", 16, 76)
        bb.tooltip_text = "花费 %d 银两" % price
        bb.pressed.connect(_buy_click.bind(sku))
        row.add_child(bb)
    return row


# ============================================================
# 出售
# ============================================================

func _equipped_slot_of(uid: String) -> String:
    if uid == "":
        return ""
    for slot in ExpansionData.SLOT_ORDER:
        if str(GameState.get_equipped_uid(str(slot))) == uid:
            return str(slot)
    return ""


func _sellable_entries() -> Array:
    var out: Array = []
    if _sell_filter == "all" or _sell_filter == "ingredient":
        for raw_iid in GameData.INGREDIENT_ORDER:
            var iid := str(raw_iid)
            var n := GameState.get_ingredient_count(iid)
            if n <= 0:
                continue
            var ing: Dictionary = GameData.get_ingredient(iid)
            out.append({"kind": "ingredient", "ref": iid, "uid": "", "name": str(ing.get("name", iid)), "art": str(ing.get("art", "")), "count": n, "quality": -1, "rarity": int(ing.get("rarity", 0)), "color": str(ing.get("color", "#d9d2bd"))})
    if _sell_filter == "all" or _sell_filter == "mineral":
        for raw_mid in ExpansionData.MINERAL_ORDER:
            var mid := str(raw_mid)
            var n2 := GameState.get_mineral_count(mid)
            if n2 <= 0:
                continue
            var m: Dictionary = ExpansionData.get_mineral(mid)
            out.append({"kind": "mineral", "ref": mid, "uid": "", "name": str(m.get("name", mid)), "art": str(m.get("art", "")), "count": n2, "quality": -1, "rarity": int(m.get("rarity", 0)), "color": ""})
    if _sell_filter == "all" or _sell_filter == "equipment":
        var eqs: Array = GameState.get_equipment()
        eqs.reverse()
        for raw_e in eqs:
            var e: Dictionary = raw_e as Dictionary
            var eid := str(e.get("id", ""))
            var ed: Dictionary = ExpansionData.get_equipment(eid)
            out.append({"kind": "equipment", "ref": eid, "uid": str(e.get("uid", "")), "name": str(ed.get("name", eid)), "art": str(ed.get("art", "")), "count": 1, "quality": clampi(int(e.get("quality", 0)), 0, 3), "rarity": int(ed.get("rarity", 0)), "color": ""})
    return out


func _sell_card(entry: Dictionary) -> PanelContainer:
    var kind := str(entry.get("kind", ""))
    var ref := str(entry.get("ref", ""))
    var uid := str(entry.get("uid", ""))
    var is_eq := kind == "equipment"
    var q := int(entry.get("quality", -1))
    var name := str(entry.get("name", ""))
    var art := str(entry.get("art", ""))
    var price := GameState.get_sell_price(kind, ref, q if is_eq else 0)
    var count := int(entry.get("count", 1))
    var accent := UIStyle.C_BONE
    if kind == "ingredient":
        accent = Color.from_string(str(entry.get("color", "#d9d2bd")), UIStyle.C_GOLD_L)
    elif kind == "mineral" or is_eq:
        accent = UIStyle.rarity_color(int(entry.get("rarity", 0)))
    var card := UIStyle.panel(8, Color(0.033, 0.048, 0.064, 0.92), Color(0.34, 0.32, 0.27, 0.6), 1, false)
    card.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    card.custom_minimum_size = Vector2(590, 0)
    var h := UIStyle.hbox(8)
    card.add_child(h)
    h.add_child(_item_icon(art, name, accent, 40))
    var v := UIStyle.vbox(0)
    v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    h.add_child(v)
    var nr := UIStyle.hbox(5)
    nr.add_child(UIStyle.label(name, 19, UIStyle.quality_color(q) if is_eq else UIStyle.C_PARCH))
    if is_eq:
        nr.add_child(UIStyle.label(str(GameData.QUALITY_NAMES[q]), 14, UIStyle.quality_color(q)))
        if _equipped_slot_of(uid) != "":
            nr.add_child(UIStyle.label("已装备", 13, UIStyle.C_GOLD_L))
    v.add_child(nr)
    var sub := ""
    if kind == "ingredient" or kind == "mineral":
        sub = "%s · 持有 %d" % ["药材" if kind == "ingredient" else "矿物", count]
    else:
        var ed: Dictionary = ExpansionData.get_equipment(ref)
        sub = "%s · %s" % [ExpansionData.slot_name(str(ed.get("slot", ""))), ExpansionData.bonus_text(ExpansionData.equipment_bonuses(ref, q))]
    var sl := UIStyle.label(sub, 13, UIStyle.C_MIST if is_eq else UIStyle.C_DIM)
    sl.clip_text = true
    sl.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
    v.add_child(sl)
    var pv := UIStyle.vbox(0)
    pv.alignment = BoxContainer.ALIGNMENT_CENTER
    pv.custom_minimum_size.x = 96
    var pl := UIStyle.label("可得 %d 银两" % price, 16, UIStyle.C_GOLD_L)
    pl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    pv.add_child(pl)
    var fl := UIStyle.label("机缘 +1", 12, UIStyle.C_DIM)
    fl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    pv.add_child(fl)
    h.add_child(pv)
    var sb := UIStyle.button("出售", "secondary", 16, 64)
    sb.tooltip_text = "售出「%s」，可得 %d 银两与机缘 +1" % [name, price]
    sb.pressed.connect(_sell_click.bind(kind, ref, uid))
    h.add_child(sb)
    return card


# ============================================================
# 操作（同时是 QA 入口；不依赖按钮 disabled 状态）
# ============================================================

func _buy_click(sku: String) -> Dictionary:
    var res: Dictionary = GameState.buy_shop_item(sku)
    _last_action = res
    if bool(res.get("ok", false)):
        var fg := int(res.get("fate_gain", 0))
        var msg := str(res.get("message", "购买成功"))
        if fg > 0:
            msg += " · 机缘 +%d" % fg
        app.toast(msg, "success", 2.0)
        Audio.play_sfx("unlock")
    else:
        app.toast("未能购得：%s" % str(res.get("error", "未知原因")), "warn", 1.8)
        Audio.play_sfx("error")
    _refresh_all()
    return res


func _equip_cosmetic_click(cid: String) -> Dictionary:
    var res: Dictionary = GameState.equip_cosmetic(cid)
    _last_action = res
    if bool(res.get("ok", false)):
        app.toast("已换上【%s】" % str(res.get("name", cid)), "success", 1.5)
        Audio.play_sfx("seal")
    else:
        app.toast("换装失败：%s" % str(res.get("error", "未知原因")), "warn", 1.5)
        Audio.play_sfx("error")
    _refresh_all()
    return res


func _sell_click(kind: String, ref_id: String, uid: String = "") -> Dictionary:
    var res: Dictionary = GameState.sell_item(kind, ref_id, uid)
    _last_action = res
    if bool(res.get("ok", false)):
        app.toast(str(res.get("message", "已售出")), "success", 1.7)
        Audio.play_sfx("seal")
    else:
        app.toast("未能售出：%s" % str(res.get("error", "未知原因")), "warn", 1.6)
        Audio.play_sfx("error")
    _refresh_all()
    return res


func _show_guide() -> void:
    var p := UIStyle.panel(26, Color(0.04, 0.056, 0.078, 0.985), UIStyle.C_GOLD_D, 2)
    p.custom_minimum_size = Vector2(760, 0)
    var v := UIStyle.vbox(8)
    p.add_child(v)
    v.add_child(UIStyle.brush("江湖商肆 · 商肆规矩", 44, UIStyle.C_GOLD_L))
    v.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 2))
    for t in [
        "一、五类货架：百草矿物（药材与矿物）、百工器具（永久生效的工具）、神兵宝匣（开匣得随机装备）、侠客装扮（称号 / 头像框 / 披风）、洞府装饰（陈设）。",
        "二、买入：点「购买」扣银两，每笔另得机缘 +1；神兵宝匣 +2。银两不足或已拥有时，按钮会显示「余额不足」「已拥有」。",
        "三、商贾算盘：持有后买入价 -10%、出售价 +10%；货架上的价格已直接折好，原价以小字注在下方。",
        "四、出售：切到「出售」页，药材 / 矿物 / 装备可换银两，每笔另得机缘 +1；正佩戴的装备售出后会自动卸下。",
        "五、装扮：购得后自动换上；已拥有的装扮可随时点「装备」重新穿戴，每槽只佩一件。"
    ]:
        var l := UIStyle.label(t, 20, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
        l.custom_minimum_size.x = 700
        v.add_child(l)
    var row := UIStyle.hbox(10)
    row.alignment = BoxContainer.ALIGNMENT_END
    var ok := UIStyle.button("知道了", "primary", 21, 150)
    ok.pressed.connect(func(): app.close_modal())
    row.add_child(ok)
    v.add_child(row)
    app.open_modal(p)


# ============================================================
# 外部状态变化 / 滚动保持
# ============================================================

func _refresh_all() -> void:
    if _content_v == null:
        return
    _refresh_queued = false
    var pos := 0
    if _tab == "sell" and _sell_scroll != null:
        pos = _sell_scroll.scroll_vertical
    elif _shop_scroll != null:
        pos = _shop_scroll.scroll_vertical
    _refresh_header()
    _build_content()
    if pos > 0:
        _restore_scroll(pos)


func _on_state_changed() -> void:
    if _refresh_queued:
        return
    _refresh_queued = true
    call_deferred("_deferred_refresh")


func _deferred_refresh() -> void:
    if not _refresh_queued:
        return
    _refresh_queued = false
    if is_inside_tree() and _content_v != null:
        _refresh_all()


func _restore_scroll(value: int) -> void:
    if value <= 0:
        return
    await get_tree().process_frame
    await get_tree().process_frame
    if not is_inside_tree():
        return
    if _tab == "sell" and _sell_scroll != null:
        _sell_scroll.scroll_vertical = value
    elif _shop_scroll != null:
        _shop_scroll.scroll_vertical = value
