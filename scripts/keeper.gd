class_name Keeper
extends Node2D
## The one who runs. Carries the oil can.

signal oil_changed(amount: float)

const SPEED := 165.0
const RADIUS := 11.0
const FULL := 100.0
const LIGHT_COST := 24.0
const LIGHT_TIME := 0.45
const REFILL_PER_SECOND := 55.0

var oil := FULL:
	set(value):
		oil = clampf(value, 0.0, FULL)
		oil_changed.emit(oil)

var lanterns: Array[Lantern] = []
var hint := ""

var _holding := 0.0
var _facing := Vector2.UP
var _step := 0.0


func _physics_process(delta: float) -> void:
	var dir := Input.get_vector("left", "right", "up", "down")
	if dir != Vector2.ZERO:
		_facing = dir.normalized()
		_step += delta * 14.0
		# A full can is heavy.
		var weight := lerpf(1.0, 0.86, oil / FULL)
		position = Coast.keep_on_land(position + dir * SPEED * weight * delta, RADIUS)
	_use(delta)
	queue_redraw()


func _use(delta: float) -> void:
	hint = ""
	var lantern := nearest_lantern()
	if position.distance_to(Coast.HUT + Vector2(50, 8)) < 44.0:
		hint = "hold to fill the can"
		if Input.is_action_pressed("light"):
			oil += REFILL_PER_SECOND * delta
		_holding = 0.0
		return
	if lantern == null or lantern.lit:
		_holding = 0.0
		return
	if oil < LIGHT_COST:
		hint = "not enough oil"
		_holding = 0.0
		return
	hint = "hold to light"
	if not Input.is_action_pressed("light"):
		_holding = 0.0
		return
	_holding += delta
	if _holding >= LIGHT_TIME:
		_holding = 0.0
		oil -= LIGHT_COST
		lantern.light()


func nearest_lantern() -> Lantern:
	for lantern in lanterns:
		if position.distance_to(lantern.position) < 34.0:
			return lantern
	return null


func _draw() -> void:
	var bob := sin(_step) * 1.5
	draw_circle(Vector2(2, 8), RADIUS, Color(0, 0, 0, 0.3))
	draw_circle(Vector2(0, bob), RADIUS, Color("#d9a441"))
	draw_circle(Vector2(0, bob - 8), 7.0, Color("#f0cfa8"))
	draw_arc(Vector2(0, bob - 10), 7.0, PI, TAU, 12, Color("#8c2f2f"), 5.0)
	# the can, on the side away from where we look
	var side := Vector2(-10 if _facing.x >= 0 else 10, bob + 3)
	draw_rect(Rect2(side - Vector2(4, 5), Vector2(8, 10)), Color("#9aa5b1"))
	if _holding > 0.0:
		draw_arc(Vector2.ZERO, 20.0, -PI / 2, -PI / 2 + TAU * _holding / LIGHT_TIME, 24,
				Color("#ffd978"), 3.0)
	if hint != "":
		var font := ThemeDB.fallback_font
		var width := font.get_string_size(hint, HORIZONTAL_ALIGNMENT_LEFT, -1, 13).x
		var x := clampf(position.x - width / 2.0, 4.0, 956.0 - width) - position.x
		draw_string(font, Vector2(x, -24), hint, HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color.WHITE)
