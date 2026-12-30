extends CanvasLayer
## Esc or Start. Stops the whole tree while it is open.

@onready var go_on: Button = $Panel/Box/GoOn
@onready var again: Button = $Panel/Box/Again
@onready var leave: Button = $Panel/Box/Leave


func _ready() -> void:
	hide()
	go_on.pressed.connect(_close)
	again.pressed.connect(_change.bind("res://scenes/game.tscn"))
	leave.pressed.connect(_change.bind("res://scenes/title.tscn"))


func _unhandled_input(event: InputEvent) -> void:
	if not event.is_action_pressed("pause"):
		return
	get_viewport().set_input_as_handled()
	if visible:
		_close()
	else:
		show()
		get_tree().paused = true
		go_on.grab_focus()


func _close() -> void:
	hide()
	get_tree().paused = false


func _change(path: String) -> void:
	get_tree().paused = false
	get_tree().change_scene_to_file(path)
