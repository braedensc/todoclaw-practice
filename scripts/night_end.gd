extends Control
## The grade, and where to go from here.

@onready var grade: Label = $Box/Grade
@onready var text: Label = $Box/Text
@onready var next: Button = $Box/Next
@onready var again: Button = $Box/Again
@onready var menu: Button = $Box/Menu


func _ready() -> void:
	var r: Dictionary = Save.last_result
	grade.text = r.grade
	var lines := [
		"Night %d is over." % (Save.night + 1),
		"%d of %d ships got past, %d on the rocks." % [r.saved, r.total, r.wrecked],
		"%d still burning at dawn, %d oil left in the can." % [r.burning, r.oil],
	]
	if r.new_best:
		lines.append("Your best so far!")
	text.text = "\n".join(lines)
	var more := Save.night + 1 < Nights.count()
	next.visible = more and Save.is_open(Save.night + 1)
	next.pressed.connect(_go.bind(Save.night + 1, "res://scenes/game.tscn"))
	again.pressed.connect(_go.bind(Save.night, "res://scenes/game.tscn"))
	menu.pressed.connect(_go.bind(Save.night, "res://scenes/title.tscn"))
	if next.visible:
		next.grab_focus()
	else:
		again.grab_focus()


func _go(which: int, path: String) -> void:
	Save.night = which
	get_tree().change_scene_to_file(path)
