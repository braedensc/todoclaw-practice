extends Node2D
## One night.

const LANTERN := preload("res://scenes/lantern.tscn")
const SHIP := preload("res://scenes/ship.tscn")
const DAWN_DELAY := 2.5

@onready var keeper: Keeper = $Keeper
@onready var hud: CanvasLayer = $Hud
@onready var posts: Node2D = $Posts
@onready var ships: Node2D = $Ships

var night := {}
var time := 0.0
var saved := 0
var wrecked := 0

var _burning := 0
var _next_ship := 0
var _by_post := {}
var _gust_in := 0.0
var _dawn_in := DAWN_DELAY
var _over := false
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	night = Nights.get_night(Save.night)
	_rng.seed = 100 + Save.night
	for index in night.lanterns:
		var lantern: Lantern = LANTERN.instantiate()
		lantern.position = Coast.post_position(index)
		lantern.burn_time = night.burn
		lantern.lit_changed.connect(_on_lit_changed)
		posts.add_child(lantern)
		keeper.lanterns.append(lantern)
		_by_post[index] = lantern
	keeper.position = Coast.HUT + Vector2(0, -74)
	_gust_in = night.get("gusts", 0.0)
	hud.show_title("Night %d: %s" % [Save.night + 1, night.name])


func _process(delta: float) -> void:
	if _over:
		return
	time += delta
	_send_ships()
	_blow(delta)
	hud.show_state(keeper.oil, saved, wrecked, night.ships.size(), _burning)
	if saved + wrecked == night.ships.size():
		_dawn_in -= delta
		if _dawn_in <= 0.0:
			_end_night()


func _send_ships() -> void:
	while _next_ship < night.ships.size() and time >= night.ships[_next_ship][0]:
		var plan: Array = night.ships[_next_ship]
		var lantern: Lantern = _by_post[plan[1]]
		var ship: Ship = SHIP.instantiate()
		var start_x := clampf(lantern.position.x + _rng.randf_range(-130, 130), 30, 930)
		ship.setup(lantern, night.speed, start_x)
		ship.foggy = night.get("fog", false)
		ship.saved.connect(func(): saved += 1)
		ship.wrecked.connect(_on_wreck)
		ships.add_child(ship)
		_next_ship += 1


## On stormy nights a gust blows out one of the burning lanterns.
func _blow(delta: float) -> void:
	if not night.has("gusts"):
		return
	_gust_in -= delta
	if _gust_in > 0.0:
		return
	_gust_in = night.gusts
	var burning: Array = keeper.lanterns.filter(func(l): return l.lit)
	if burning.is_empty():
		return
	burning[_rng.randi() % burning.size()].put_out()
	hud.show_title("A gust!")


func _on_lit_changed(lit: bool) -> void:
	_burning += 1 if lit else -1


func _on_wreck() -> void:
	wrecked += 1
	hud.flash()


func _end_night() -> void:
	_over = true
	var total: int = night.ships.size()
	var grade := Nights.grade(saved, wrecked, total, _burning, keeper.oil)
	Save.last_result = {
		"grade": grade,
		"saved": saved,
		"wrecked": wrecked,
		"total": total,
		"burning": _burning,
		"oil": int(keeper.oil),
		"new_best": Save.keep(Save.night, grade),
	}
	get_tree().change_scene_to_file("res://scenes/night_end.tscn")
