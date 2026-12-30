class_name Lantern
extends Node2D
## A lantern on a post. Burns for a while and goes out.

signal lit_changed(lit: bool)

var lit := false
var burn_time := 30.0
var burn_left := 0.0

var _time := 0.0


func light() -> void:
	burn_left = burn_time
	lit = true
	lit_changed.emit(true)


func put_out() -> void:
	if not lit:
		return
	lit = false
	burn_left = 0.0
	lit_changed.emit(false)


func _process(delta: float) -> void:
	_time += delta
	if lit:
		burn_left -= delta
		if burn_left <= 0.0:
			put_out()
	queue_redraw()


func _draw() -> void:
	draw_line(Vector2(0, 14), Vector2(0, -8), Color("#6b4a32"), 4.0)
	if lit:
		var flicker := 1.0 + sin(_time * 11.0 + position.x) * 0.06
		draw_circle(Vector2(0, -16), 34.0 * flicker, Color(1.0, 0.8, 0.35, 0.13))
		draw_circle(Vector2(0, -16), 18.0 * flicker, Color(1.0, 0.8, 0.35, 0.22))
	draw_rect(Rect2(-7, -24, 14, 16), Color("#ffd978") if lit else Color("#39404e"))
	draw_colored_polygon(PackedVector2Array([
		Vector2(-10, -24), Vector2(0, -32), Vector2(10, -24),
	]), Color("#8a5a3b"))
	if lit:
		var share := burn_left / burn_time
		var colour := Color("#9fd67a") if share > 0.3 else Color("#ff6b4a")
		draw_rect(Rect2(-12, 18, 24, 4), Color(0, 0, 0, 0.5))
		draw_rect(Rect2(-12, 18, 24 * share, 4), colour)
