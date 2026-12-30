extends Control
## Pick a night. Later ones open once the one before went well enough.

@onready var list: VBoxContainer = $List
@onready var quit: Button = $Quit


func _ready() -> void:
	var first: Button = null
	for i in Nights.count():
		var button := Button.new()
		var best := Save.best(i)
		button.text = "Night %d   %s" % [i + 1, Nights.get_night(i).name]
		if best != "":
			button.text += "   [%s]" % best
		button.disabled = not Save.is_open(i)
		button.pressed.connect(_start.bind(i))
		list.add_child(button)
		if not button.disabled and (first == null or i <= Save.night):
			first = button
	quit.pressed.connect(func(): get_tree().quit())
	first.grab_focus()


func _start(which: int) -> void:
	Save.night = which
	get_tree().change_scene_to_file("res://scenes/game.tscn")


func _draw() -> void:
	# a big lantern beside the list
	var at := Vector2(170, 280)
	draw_circle(at, 110, Color(1.0, 0.8, 0.35, 0.08))
	draw_circle(at, 70, Color(1.0, 0.8, 0.35, 0.12))
	draw_line(at + Vector2(0, 50), at + Vector2(0, 180), Color("#6b4a32"), 12.0)
	draw_rect(Rect2(at + Vector2(-30, -40), Vector2(60, 90)), Color("#ffd978"))
	draw_colored_polygon(PackedVector2Array([
		at + Vector2(-44, -40), at + Vector2(0, -80), at + Vector2(44, -40),
	]), Color("#8a5a3b"))
