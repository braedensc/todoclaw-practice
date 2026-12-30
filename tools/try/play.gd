extends SceneTree
## Plays the game by a plan, with real key and mouse events, and writes down
## what is on the screen. Used by play.sh. The plan's words are in steps.md.

const KEYS := {
	"space": KEY_SPACE, "e": KEY_E, "escape": KEY_ESCAPE, "p": KEY_P, "enter": KEY_ENTER,
	"up": KEY_UP, "down": KEY_DOWN, "left": KEY_LEFT, "right": KEY_RIGHT,
	"w": KEY_W, "a": KEY_A, "s": KEY_S, "d": KEY_D,
}
const PAD := {"a": JOY_BUTTON_A, "start": JOY_BUTTON_START}
# The barrel by the hut, as coast.gd draws it.
const BARREL := Vector2(530, 478)

var _out := ""
var _log: FileAccess
var _number := 0
var _scene: Node = null
var _held := {}
var _ships := {}
var _lit := {}
var _title := ""


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	_out = args[1]
	_log = FileAccess.open(_out + "/log.txt", FileAccess.WRITE)
	_run(FileAccess.get_file_as_string(args[0]))


func _say(text: String) -> void:
	_log.store_line(text)
	_log.flush()


func _run(plan: String) -> void:
	# With --script Godot opens no screen itself, so the game's first one is opened here.
	# Frames are only drawn for the pictures, which saves most of the time.
	# This needs --fixed-fps, and has to go if the game gets GPU particles.
	RenderingServer.render_loop_enabled = false
	await process_frame
	change_scene_to_file(ProjectSettings.get_setting("application/run/main_scene"))
	await _frames(10)
	_describe()
	await _picture("start")
	for line in plan.split("\n"):
		line = line.strip_edges()
		if line == "" or line.begins_with("#"):
			continue
		_number += 1
		_say("\n> %d  %s" % [_number, line])
		var words := line.split(" ", false)
		if not await _act(words, line):
			_say("STOPPED: not understood, or not possible here")
			quit(1)
			return
		await _frames(6)
		_describe()
		await _picture(words[0])
	_say("\nthe plan is through")
	quit(0)


func _act(words: PackedStringArray, line: String) -> bool:
	var what := words[0]
	var name := words[1].to_lower() if words.size() > 1 else ""
	if what == "wait" and words.size() == 2:
		await _frames(int(words[1].to_float() * 60))
	elif what == "tap" and words.size() == 2 and KEYS.has(name):
		_key(name, true)
		await _frames(3)
		_key(name, false)
	elif what == "hold" and words.size() == 3 and KEYS.has(name):
		_key(name, true)
		await _frames(int(words[2].to_float() * 60))
		_key(name, false)
	elif what == "pad" and PAD.has(name):
		_pad(PAD[name], true)
		await _frames(int(words[2].to_float() * 60) if words.size() == 3 else 3)
		_pad(PAD[name], false)
	elif what == "stick" and words.size() == 4:
		_stick(words[1].to_float(), words[2].to_float())
		await _frames(int(words[3].to_float() * 60))
		_stick(0, 0)
	elif what == "click" and words.size() >= 2:
		return await _click(line.substr(6).strip_edges())
	elif what == "walk" and words.size() >= 2:
		if _keeper() == null:
			return false
		if name == "barrel":
			await _walk(BARREL)
		elif name == "lantern" and words.size() == 3 and _lantern(int(words[2])) != null:
			await _walk(_lantern(int(words[2])).position)
		elif words.size() == 3 and words[1].is_valid_float():
			await _walk(Vector2(words[1].to_float(), words[2].to_float()))
		else:
			return false
	elif what == "tend" and words.size() <= 2:
		if _keeper() == null:
			return false
		await _tend(words[1].to_float() if words.size() == 2 else 999.0)
	elif what == "dawn" and words.size() == 1:
		# Does nothing until the night is over.
		var left := 60 * 200
		while _keeper() != null and left > 0 and not paused:
			await _frames(1)
			left -= 1
	else:
		return false
	return true


# ---------- input: the same events a keyboard, mouse or gamepad would send

func _key(name: String, down: bool) -> void:
	var event := InputEventKey.new()
	event.physical_keycode = KEYS[name]
	event.keycode = KEYS[name]
	event.pressed = down
	Input.parse_input_event(event)
	Input.flush_buffered_events()


func _pad(button: int, down: bool) -> void:
	var event := InputEventJoypadButton.new()
	event.button_index = button
	event.pressed = down
	Input.parse_input_event(event)
	Input.flush_buffered_events()


func _stick(x: float, y: float) -> void:
	for pair in [[JOY_AXIS_LEFT_X, x], [JOY_AXIS_LEFT_Y, y]]:
		var event := InputEventJoypadMotion.new()
		event.axis = pair[0]
		event.axis_value = pair[1]
		Input.parse_input_event(event)
	Input.flush_buffered_events()


func _click(text: String) -> bool:
	for node in _controls(root):
		if node is Button and node.text.begins_with(text):
			var at: Vector2 = node.get_global_transform_with_canvas() * (node.size / 2)
			if node.disabled:
				_say("  the button \"%s\" is greyed out, clicking it anyway" % node.text)
			var move := InputEventMouseMotion.new()
			move.position = at
			move.global_position = at
			Input.parse_input_event(move)
			for down in [true, false]:
				var event := InputEventMouseButton.new()
				event.button_index = MOUSE_BUTTON_LEFT
				event.position = at
				event.global_position = at
				event.pressed = down
				Input.parse_input_event(event)
				Input.flush_buffered_events()
				await _frames(2)
			return true
	_say("  there is no button \"%s\" to be seen" % text)
	return false


func _hold_dirs(wanted: Array) -> void:
	for name in ["left", "right", "up", "down"]:
		var down: bool = name in wanted
		if down != _held.get(name, false):
			_key(name, down)
			_held[name] = down


## One frame of walking towards a point. True once there.
func _step_to(to: Vector2, memory: Dictionary) -> bool:
	var keeper := _keeper()
	var off := to - keeper.position
	if off.length() < 8.0:
		_hold_dirs([])
		return true
	var wanted := []
	if off.x < -4: wanted.append("left")
	if off.x > 4: wanted.append("right")
	if off.y < -4: wanted.append("up")
	if off.y > 4: wanted.append("down")
	# Stuck behind a rock? Go sideways for a moment.
	memory.count = memory.get("count", 0) + 1
	if memory.count % 30 == 0:
		if memory.has("at") and keeper.position.distance_to(memory.at) < 20.0:
			memory.aside = 25
		memory.at = keeper.position
	if memory.get("aside", 0) > 0:
		memory.aside -= 1
		wanted = ["left" if off.x < 0 else "right"] if absf(off.y) > absf(off.x) else ["down"]
	_hold_dirs(wanted)
	return false


func _walk(to: Vector2) -> void:
	var memory := {}
	for i in 60 * 12:
		if _keeper() == null or paused or _step_to(to, memory):
			break
		await _frames(1)
	_hold_dirs([])


## A simple keeper: lights the lantern of the ship that is nearest to the shore,
## and fills the can when it can't light any more. Always plays the same way.
func _tend(seconds: float) -> void:
	var memory := {}
	var lighting := false
	for i in int(seconds * 60):
		var keeper := _keeper()
		if keeper == null or paused:
			break
		var target: Node2D = null
		var nearest := 1e9
		for ship in current_scene.get_node("Ships").get_children():
			if ship.state != 0:
				continue
			var lantern: Node2D = ship.lantern
			var shore := Vector2(lantern.position.x, lantern.position.y - 42)
			var far: float = ship.position.distance_to(shore)
			if lantern.lit and lantern.burn_left > maxf(far - 115.0, 0.0) / ship.speed + 1.0:
				continue
			if far < nearest:
				nearest = far
				target = lantern
		var want := false
		if keeper.oil < 24.0 or (target == null and keeper.oil < 70.0):
			if _step_to(BARREL, memory):
				want = keeper.oil < 99.0
		elif target != null:
			if _step_to(target.position, memory):
				want = not target.lit
		else:
			_hold_dirs([])
		if want != lighting:
			_key("space", want)
			lighting = want
		await _frames(1)
	_hold_dirs([])
	if lighting:
		_key("space", false)


# ---------- watching

func _frames(count: int) -> void:
	for i in count:
		await process_frame
		_watch()


func _keeper() -> Node2D:
	if current_scene == null or current_scene.name != "Game":
		return null
	return current_scene.get_node("Keeper")


## Lanterns are numbered by their place on the coast, 1 (far left) to 6.
func _post(x: float) -> int:
	var posts := [70.0, 230.0, 390.0, 550.0, 720.0, 890.0]
	for i in posts.size():
		if absf(posts[i] - x) < 40.0:
			return i + 1
	return 0


func _lantern(number: int) -> Node2D:
	for lantern in current_scene.get_node("Posts").get_children():
		if _post(lantern.position.x) == number:
			return lantern
	return null


func _clock() -> String:
	return "%5.1fs" % current_scene.time


func _watch() -> void:
	if current_scene != _scene:
		_scene = current_scene
		_ships = {}
		_lit = {}
		_title = ""
		if _scene != null:
			_say("  -- screen: %s" % _scene.name)
	if _keeper() == null:
		return
	var title: Label = current_scene.get_node("Hud/Title")
	if title.modulate.a <= 0.0:
		_title = ""
	elif title.text != _title:
		_title = title.text
		_say("  %s  the words \"%s\" come up" % [_clock(), _title])
	for lantern in current_scene.get_node("Posts").get_children():
		var key := _post(lantern.position.x)
		if lantern.lit != _lit.get(key, false):
			_lit[key] = lantern.lit
			_say("  %s  lantern %d %s" % [_clock(), key, "is lit, can %d" % int(_keeper().oil) if lantern.lit else "goes out"])
	for ship in current_scene.get_node("Ships").get_children():
		var id := ship.get_instance_id()
		if not _ships.has(id):
			_ships[id] = [_ships.size() + 1, -1]
		if _ships[id][1] != ship.state:
			_ships[id][1] = ship.state
			_say("  %s  ship %d %s lantern %d" % [_clock(), _ships[id][0],
					["comes in, steering by", "gets past, thanks to", "runs on the rocks below"][ship.state],
					_post(ship.lantern.position.x)])


## Every control that is shown, hidden parts left out.
func _controls(node: Node) -> Array:
	var found := []
	if (node is CanvasLayer or node is CanvasItem) and not node.visible:
		return found
	if node is Control:
		found.append(node)
	for child in node.get_children():
		found.append_array(_controls(child))
	return found


func _describe() -> void:
	if current_scene == null:
		_say("  no screen")
		return
	var texts := []
	var focus := root.gui_get_focus_owner()
	for node in _controls(root):
		if not (node is Label or node is Button) or node.text == "" or node.modulate.a <= 0.01:
			continue
		var text := "\"%s\"" % node.text.replace("\n", " / ")
		if node is Button:
			text = "button " + text + (" (greyed out)" if node.disabled else "") + (" (focus)" if node == focus else "")
		texts.append(text)
	_say("  on screen %s%s: %s" % [current_scene.name, " (paused)" if paused else "", "; ".join(texts)])
	var keeper := _keeper()
	if keeper != null:
		var lamps := []
		for lantern in current_scene.get_node("Posts").get_children():
			lamps.append("%d %s" % [_post(lantern.position.x), "%.0fs left" % lantern.burn_left if lantern.lit else "dark"])
		_say("  %s  keeper at %d,%d  can %.0f  hint \"%s\"  lanterns: %s  ships on the sea: %d" % [
				_clock(), keeper.position.x, keeper.position.y, keeper.oil, keeper.hint, ", ".join(lamps),
				current_scene.get_node("Ships").get_child_count()])
	var saved := "user://best.cfg"
	_say("  best.cfg: %s" % (FileAccess.get_file_as_string(saved).replace("[best]", "").strip_edges().replace("\n", " ") if FileAccess.file_exists(saved) else "none"))


func _picture(name: String) -> void:
	RenderingServer.render_loop_enabled = true
	await _frames(5)
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("%s/%03d-%s.png" % [_out, _number, name])
	RenderingServer.render_loop_enabled = false


func _finalize() -> void:
	if _log != null:
		_say("the game has ended")
