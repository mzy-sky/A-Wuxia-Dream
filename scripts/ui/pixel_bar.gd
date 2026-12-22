extends Control
class_name PixelBar

var value: float = 0.0
var max_value: float = 1.0
var fill_color: Color = Color(0.72, 0.25, 0.2)
var fill_hi: Color = Color(0.95, 0.45, 0.32)
var back_color: Color = Color(0.03, 0.04, 0.05, 0.95)
var border_color: Color = Color(0.63, 0.51, 0.29)
var segments: int = 0

func _ready() -> void:
    mouse_filter = Control.MOUSE_FILTER_IGNORE
    if custom_minimum_size == Vector2.ZERO:
        custom_minimum_size = Vector2(120, 16)
    queue_redraw()

func set_values(v: float, m: float) -> void:
    value = maxf(0.0, v)
    max_value = maxf(1.0, m)
    queue_redraw()

func _draw() -> void:
    var w := size.x
    var h := size.y
    draw_rect(Rect2(0, 0, w, h), back_color)
    var ratio := clampf(value / max_value, 0.0, 1.0)
    var fw := roundf(w * ratio)
    if fw >= 4.0:
        draw_rect(Rect2(2, 2, fw - 4, h - 4), fill_color)
        draw_rect(Rect2(2, 2, fw - 4, maxf(1.0, floorf((h - 4) * 0.45))), fill_hi)
    if segments > 0:
        for i in range(1, segments):
            var x := roundf(w * float(i) / float(segments))
            draw_line(Vector2(x, 2), Vector2(x, h - 2), Color(0.02, 0.025, 0.03, 0.35), 1.0)
    draw_rect(Rect2(0, 0, w, h), border_color, false, 2.0)
