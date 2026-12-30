extends Node
## Keeps the best grade of every night, and which night is being played.

const PATH := "user://best.cfg"
const ORDER := ["", "D", "C", "B", "A", "S"]

var night := 0
var last_result := {}

var _file := ConfigFile.new()


func _ready() -> void:
	_setup_input()
	var err := _file.load(PATH)
	if err != OK and err != ERR_FILE_NOT_FOUND:
		# A broken file is not worth a crash, we just start over.
		push_warning("Could not read %s (error %d)" % [PATH, err])
		_file = ConfigFile.new()


func best(which: int) -> String:
	return str(_file.get_value("best", "night%d" % (which + 1), ""))


func keep(which: int, grade: String) -> bool:
	if ORDER.find(grade) <= ORDER.find(best(which)):
		return false
	_file.set_value("best", "night%d" % (which + 1), grade)
	var err := _file.save(PATH)
	if err != OK:
		push_warning("Could not write %s (error %d)" % [PATH, err])
	return true


func is_open(which: int) -> bool:
	if which == 0:
		return true
	return ORDER.find(best(which - 1)) >= ORDER.find("C")


# The input map is made here, because editing it by hand in project.godot
# is no fun at all.
func _setup_input() -> void:
	_action("left", [KEY_LEFT, KEY_A], [], JOY_AXIS_LEFT_X, -1.0)
	_action("right", [KEY_RIGHT, KEY_D], [], JOY_AXIS_LEFT_X, 1.0)
	_action("up", [KEY_UP, KEY_W], [], JOY_AXIS_LEFT_Y, -1.0)
	_action("down", [KEY_DOWN, KEY_S], [], JOY_AXIS_LEFT_Y, 1.0)
	_action("light", [KEY_SPACE, KEY_E], [JOY_BUTTON_A])
	_action("pause", [KEY_ESCAPE, KEY_P], [JOY_BUTTON_START])


func _action(action: String, keys: Array, buttons: Array, axis := -1, way := 0.0) -> void:
	if InputMap.has_action(action):
		return
	InputMap.add_action(action, 0.25)
	for key in keys:
		var ev := InputEventKey.new()
		ev.physical_keycode = key
		InputMap.action_add_event(action, ev)
	for button in buttons:
		var ev := InputEventJoypadButton.new()
		ev.button_index = button
		InputMap.action_add_event(action, ev)
	if axis >= 0:
		var motion := InputEventJoypadMotion.new()
		motion.axis = axis
		motion.axis_value = way
		InputMap.action_add_event(action, motion)
