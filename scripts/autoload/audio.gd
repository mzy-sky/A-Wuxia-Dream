extends Node

## 原创配乐与音效播放器。素材缺失时静默降级。
const BGM_PATHS := {
    "title": "res://assets/audio/bgm_title.wav",
    "battle": "res://assets/audio/bgm_battle.wav",
    "sanctum": "res://assets/audio/bgm_sanctum.wav",
}
const SFX_EXT := ".wav"
const SFX_DIR := "res://assets/audio/sfx/"

var current_bgm: String = ""
var _bgm_player: AudioStreamPlayer
var _sfx_players: Array[AudioStreamPlayer] = []
var _sfx_next: int = 0
var _bgm_cache: Dictionary = {}
var _sfx_cache: Dictionary = {}
var _music_vol: float = 0.65
var _sfx_vol: float = 0.8

func _ready() -> void:
    process_mode = Node.PROCESS_MODE_ALWAYS
    _bgm_player = AudioStreamPlayer.new()
    _bgm_player.name = "BgmPlayer"
    add_child(_bgm_player)
    for i in range(10):
        var p := AudioStreamPlayer.new()
        p.name = "SfxPlayer%d" % i
        add_child(p)
        _sfx_players.append(p)
    GameState.state_changed.connect(_on_state_changed)
    _read_volumes()

func _read_volumes() -> void:
    _music_vol = clampf(float(GameState.get_setting("music", 0.65)), 0.0, 1.0)
    _sfx_vol = clampf(float(GameState.get_setting("sfx", 0.8)), 0.0, 1.0)
    if _bgm_player != null:
        _bgm_player.volume_db = _to_db(_music_vol)
    for p in _sfx_players:
        p.volume_db = _to_db(_sfx_vol)

func _on_state_changed() -> void:
    _read_volumes()

func _to_db(v: float) -> float:
    if v <= 0.001:
        return -80.0
    return linear_to_db(clampf(v, 0.0, 1.0))

func _load_bgm(track: String) -> AudioStream:
    if _bgm_cache.has(track):
        return _bgm_cache[track]
    var path := str(BGM_PATHS.get(track, ""))
    if path == "" or not ResourceLoader.exists(path):
        return null
    var s: AudioStream = load(path)
    if s is AudioStreamWAV:
        var w: AudioStreamWAV = s
        w.loop_mode = AudioStreamWAV.LOOP_FORWARD
        w.loop_begin = 0
        w.loop_end = int(w.get_length() * w.mix_rate)
    _bgm_cache[track] = s
    return s

func play_bgm(track: String) -> void:
    if current_bgm == track and _bgm_player.playing:
        return
    current_bgm = track
    var s := _load_bgm(track)
    if s == null:
        _bgm_player.stop()
        return
    _bgm_player.stream = s
    _bgm_player.volume_db = _to_db(_music_vol)
    _bgm_player.play()

func stop_bgm() -> void:
    current_bgm = ""
    if _bgm_player != null:
        _bgm_player.stop()

func _load_sfx(name: String) -> AudioStream:
    if _sfx_cache.has(name):
        return _sfx_cache[name]
    var path := SFX_DIR + name + SFX_EXT
    if not ResourceLoader.exists(path):
        return null
    var s: AudioStream = load(path)
    _sfx_cache[name] = s
    return s

func play_sfx(name: String) -> void:
    if _sfx_vol <= 0.001:
        return
    var s := _load_sfx(name)
    if s == null:
        return
    var p: AudioStreamPlayer = null
    for i in range(_sfx_players.size()):
        var idx := (_sfx_next + i) % _sfx_players.size()
        if not _sfx_players[idx].playing:
            p = _sfx_players[idx]
            _sfx_next = (idx + 1) % _sfx_players.size()
            break
    if p == null:
        p = _sfx_players[_sfx_next]
        _sfx_next = (_sfx_next + 1) % _sfx_players.size()
    p.stream = s
    p.volume_db = _to_db(_sfx_vol)
    p.play()
