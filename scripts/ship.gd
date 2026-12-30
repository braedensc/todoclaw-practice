class_name Ship
extends Node2D
## Comes down from the top. If its lantern burns when the ship gets close,
## it turns away. If not, it runs onto the shore.

signal saved
signal wrecked

enum State { COMING, LEAVING, SINKING }

## How far off the shore the helmsman looks for the light.
const LOOK_DISTANCE := 115.0

var lantern: Lantern
var speed := 18.0
var foggy := false
var state := State.COMING

var _time := 0.0
var _gone := 0.0
var _drift := 0.0


func setup(target: Lantern, how_fast: float, start_x: float) -> void:
	lantern = target
	speed = how_fast
	position = Vector2(start_x, 46)


func _process(delta: float) -> void:
	_time += delta
	match state:
		State.COMING:
			_sail(delta)
		State.LEAVING:
			_gone += delta
			position += Vector2(_drift, -0.5).normalized() * speed * 2.5 * delta
			modulate.a = 1.0 - _gone / 3.0
		State.SINKING:
			_gone += delta
			rotation = minf(_gone * 0.5, 0.7)
			modulate.a = 1.0 - _gone / 3.0
	if _gone >= 3.0:
		queue_free()
	queue_redraw()


func _sail(delta: float) -> void:
	var shore := Vector2(lantern.position.x, Coast.shore_y(lantern.position.x) - 12)
	position = position.move_toward(shore, speed * delta)
	var left := position.distance_to(shore)
	if left <= LOOK_DISTANCE and lantern.lit:
		state = State.LEAVING
		_drift = 1.0 if position.x < 480 else -1.0
		saved.emit()
	elif left <= 1.0:
		state = State.SINKING
		wrecked.emit()


func _draw() -> void:
	var roll := sin(_time * 2.0) * 1.5
	draw_colored_polygon(PackedVector2Array([
		Vector2(-20, roll), Vector2(20, roll), Vector2(12, 10 + roll), Vector2(-12, 10 + roll),
	]), Color("#8d6a4a"))
	draw_line(Vector2(0, roll), Vector2(0, -24 + roll), Color("#c9b98a"), 2.0)
	draw_colored_polygon(PackedVector2Array([
		Vector2(2, -23 + roll), Vector2(18, -4 + roll), Vector2(2, -4 + roll),
	]), Color("#e8e4d8"))
	if state == State.COMING and not foggy:
		# a faint line to show where she is heading
		var to := Vector2(lantern.position.x - position.x,
				Coast.shore_y(lantern.position.x) - position.y)
		draw_dashed_line(Vector2(0, 14), to, Color(1, 1, 1, 0.12), 1.0, 6.0)
	elif state == State.COMING:
		draw_circle(Vector2(0, -6), 30.0, Color(0.75, 0.8, 0.85, 0.22))
