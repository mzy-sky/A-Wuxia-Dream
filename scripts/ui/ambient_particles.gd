extends Control
class_name AmbientParticles

var mode: String = "petal"
var count: int = 24
var _ps: Array = []
var _rng := RandomNumberGenerator.new()
var _t: float = 0.0
var _w: float = 1280.0
var _h: float = 720.0
var _ready_done: bool = false

func _ready() -> void:
    mouse_filter = Control.MOUSE_FILTER_IGNORE
    _rng.seed = 20261215
    _w = maxf(1280.0, size.x)
    _h = maxf(720.0, size.y)
    for i in range(count):
        _ps.append(_new_particle(true))
    _ready_done = true
    set_process(true)

func _new_particle(anywhere: bool = false) -> Dictionary:
    var p := {"x": _rng.randf_range(0.0, _w), "y": _rng.randf_range(0.0, _h) if anywhere else _h + 10.0, "s": 2.0, "vx": 0.0, "vy": 10.0, "ph": _rng.randf_range(0.0, TAU), "sp": _rng.randf_range(0.4, 1.4), "a": 0.5, "col": Color(1, 1, 1, 0.6)}
    if mode == "ember":
        p["s"] = float(_rng.randi_range(1, 3))
        p["x"] = _rng.randf_range(0.0, _w)
        p["y"] = _h + 8.0 if not anywhere else _rng.randf_range(0.0, _h)
        p["vx"] = _rng.randf_range(-4.0, 4.0)
        p["vy"] = -_rng.randf_range(14.0, 36.0)
        p["a"] = _rng.randf_range(0.35, 0.8)
        p["col"] = [Color(0.95, 0.64, 0.32, 1.0), Color(0.9, 0.45, 0.24, 1.0), Color(0.96, 0.82, 0.5, 1.0)][_rng.randi_range(0, 2)]
    elif mode == "dust":
        p["s"] = float(_rng.randi_range(1, 2))
        p["x"] = _rng.randf_range(0.0, _w)
        p["y"] = _h + 8.0 if not anywhere else _rng.randf_range(0.0, _h)
        p["vx"] = _rng.randf_range(-3.0, 3.0)
        p["vy"] = -_rng.randf_range(5.0, 14.0)
        p["a"] = _rng.randf_range(0.2, 0.6)
        p["col"] = [Color(0.92, 0.82, 0.58, 1.0), Color(0.57, 0.79, 0.69, 1.0), Color(0.8, 0.86, 0.85, 1.0)][_rng.randi_range(0, 2)]
    else:
        p["s"] = float(_rng.randi_range(2, 4))
        p["x"] = _rng.randf_range(0.0, _w)
        p["y"] = _h + 10.0 if not anywhere else _rng.randf_range(0.0, _h)
        p["vx"] = _rng.randf_range(8.0, 26.0)
        p["vy"] = _rng.randf_range(10.0, 26.0)
        p["a"] = _rng.randf_range(0.35, 0.75)
        p["col"] = [Color(0.8, 0.27, 0.22, 1.0), Color(0.9, 0.45, 0.3, 1.0), Color(0.78, 0.62, 0.35, 1.0)][_rng.randi_range(0, 2)]
    return p

func _process(delta: float) -> void:
    _t += delta
    for i in range(_ps.size()):
        var p: Dictionary = _ps[i]
        if mode == "ember":
            p["x"] += (p["vx"] + sin(_t * p["sp"] + p["ph"]) * 8.0) * delta
            p["y"] += p["vy"] * delta
        elif mode == "dust":
            p["x"] += (p["vx"] + sin(_t * p["sp"] + p["ph"]) * 5.0) * delta
            p["y"] += p["vy"] * delta
        else:
            p["x"] += (p["vx"] + sin(_t * p["sp"] + p["ph"]) * 18.0) * delta
            p["y"] += p["vy"] * delta
        if p["y"] < -16.0 or p["y"] > _h + 18.0 or p["x"] > _w + 20.0 or p["x"] < -20.0:
            var np := _new_particle(false)
            if mode != "ember" and mode != "dust" and _rng.randf() < 0.5:
                np["x"] = -8.0
                np["y"] = _rng.randf_range(0.0, _h * 0.75)
            _ps[i] = np
    queue_redraw()

func _draw() -> void:
    for p in _ps:
        var c: Color = p["col"]
        var alpha: float = float(p["a"])
        if mode == "ember":
            alpha *= 0.72 + 0.28 * sin(_t * 2.2 + p["ph"])
        c.a = alpha
        var s: float = float(p["s"])
        draw_rect(Rect2(Vector2(p["x"], p["y"]).floor(), Vector2(s, s)), c)
