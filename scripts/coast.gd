class_name Coast
extends Node2D
## The land, the sea and everything on it that does not move.
## Also answers where one can walk.

# The shore from left to right. Sea is above it.
const SHORE := [
	Vector2(-20, 262), Vector2(70, 250), Vector2(150, 272), Vector2(250, 246),
	Vector2(340, 282), Vector2(430, 252), Vector2(520, 240), Vector2(610, 274),
	Vector2(700, 256), Vector2(790, 284), Vector2(880, 250), Vector2(980, 260),
]
const POSTS := [70.0, 230.0, 390.0, 550.0, 720.0, 890.0]
const HUT := Vector2(480, 470)
# x, y, radius
const ROCKS := [
	Vector3(160, 372, 26), Vector3(318, 440, 20), Vector3(640, 384, 30),
	Vector3(800, 455, 22), Vector3(470, 340, 18),
]

var _time := 0.0
var _stars: Array[Vector2] = []
var _tufts: Array[Vector2] = []


func _ready() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	for i in 40:
		_stars.append(Vector2(rng.randf_range(0, 960), rng.randf_range(44, 200)))
	while _tufts.size() < 70:
		var p := Vector2(rng.randf_range(0, 960), rng.randf_range(300, 535))
		if p.distance_to(HUT) > 60:
			_tufts.append(p)


func _process(delta: float) -> void:
	_time += delta
	queue_redraw()


static func shore_y(x: float) -> float:
	for i in SHORE.size() - 1:
		var a: Vector2 = SHORE[i]
		var b: Vector2 = SHORE[i + 1]
		if x >= a.x and x <= b.x:
			return lerpf(a.y, b.y, (x - a.x) / (b.x - a.x))
	return SHORE[-1].y


static func post_position(index: int) -> Vector2:
	var x: float = POSTS[index]
	return Vector2(x, shore_y(x) + 30)


## Moves a point back onto the land and out of the rocks.
static func keep_on_land(p: Vector2, radius: float) -> Vector2:
	p.x = clampf(p.x, radius, 960 - radius)
	for rock in ROCKS:
		var centre := Vector2(rock.x, rock.y)
		var reach: float = rock.z + radius
		if p.distance_to(centre) < reach:
			var out := (p - centre).normalized()
			if out == Vector2.ZERO:
				out = Vector2.DOWN
			p = centre + out * reach
	p.y = clampf(p.y, shore_y(p.x) + radius, 540 - radius)
	return p


func _draw() -> void:
	draw_rect(Rect2(0, 0, 960, 320), Color("#10233f"))
	for star in _stars:
		var a := 0.15 + 0.15 * sin(_time * 1.3 + star.x)
		draw_circle(star, 1.0, Color(0.8, 0.85, 1.0, a))
	for row in 6:
		var y := 60.0 + row * 32.0
		for col in 9:
			var x := col * 120.0 + fmod(row * 47.0 + _time * 9.0, 120.0) - 60.0
			var wave := y + sin(_time * 1.7 + col + row) * 2.5
			draw_line(Vector2(x, wave), Vector2(x + 26, wave), Color(0.45, 0.6, 0.8, 0.22), 2.0)

	var land := PackedVector2Array(SHORE)
	land.append(Vector2(980, 560))
	land.append(Vector2(-20, 560))
	draw_colored_polygon(land, Color("#2c3a2c"))
	draw_polyline(PackedVector2Array(SHORE), Color("#c9b98a"), 9.0)
	var foam := PackedVector2Array()
	for p in SHORE:
		foam.append(p + Vector2(0, -7 + sin(_time * 2.0 + p.x) * 2.0))
	draw_polyline(foam, Color(0.9, 0.95, 1.0, 0.45), 2.0)

	for tuft in _tufts:
		draw_line(tuft, tuft + Vector2(-3, -7), Color("#4b6340"), 1.5)
		draw_line(tuft, tuft + Vector2(3, -6), Color("#4b6340"), 1.5)
	for rock in ROCKS:
		var c := Vector2(rock.x, rock.y)
		draw_circle(c + Vector2(3, 4), rock.z, Color(0, 0, 0, 0.3))
		draw_circle(c, rock.z, Color("#5b6270"))
		draw_circle(c + Vector2(-rock.z * 0.25, -rock.z * 0.3), rock.z * 0.45, Color("#737b8a"))
	_draw_hut()


func _draw_hut() -> void:
	draw_rect(Rect2(HUT + Vector2(-34, -22), Vector2(68, 44)), Color("#7a4f36"))
	draw_colored_polygon(PackedVector2Array([
		HUT + Vector2(-42, -20), HUT + Vector2(0, -52), HUT + Vector2(42, -20),
	]), Color("#a8463a"))
	draw_rect(Rect2(HUT + Vector2(-8, -2), Vector2(16, 24)), Color("#2b1b12"))
	draw_rect(Rect2(HUT + Vector2(16, -12), Vector2(11, 11)), Color("#ffd978"))
	# the oil barrel
	var barrel := HUT + Vector2(50, 8)
	draw_circle(barrel, 13, Color("#3f2d20"))
	draw_arc(barrel, 9, 0, TAU, 20, Color("#c28b3a"), 2.0)
