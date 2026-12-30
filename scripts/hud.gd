extends CanvasLayer
## Numbers at the top, a title now and then, and a red flash for a wreck.

@onready var oil_bar: ProgressBar = $Top/Oil
@onready var oil_label: Label = $Top/OilText
@onready var ships_label: Label = $Top/Ships
@onready var lamps_label: Label = $Top/Lamps
@onready var title: Label = $Title
@onready var red: ColorRect = $Red

var _title_left := 0.0


func show_state(oil: float, saved: int, wrecked: int, total: int, burning: int) -> void:
	oil_bar.value = oil
	var too_little := oil < Keeper.LIGHT_COST
	oil_label.text = "oil %d" % int(oil)
	if too_little:
		oil_label.text += ", too little to light"
	oil_bar.self_modulate = Color(1.0, 0.4, 0.3) if too_little else Color.WHITE
	ships_label.text = "safe %d   lost %d   of %d" % [saved, wrecked, total]
	lamps_label.text = "burning %d" % burning


func show_title(text: String) -> void:
	title.text = text
	title.modulate.a = 1.0
	_title_left = 2.5


func flash() -> void:
	red.color.a = 0.45


func _process(delta: float) -> void:
	red.color.a = maxf(red.color.a - delta, 0.0)
	if _title_left > 0.0:
		_title_left -= delta
		title.modulate.a = clampf(_title_left, 0.0, 1.0)
	else:
		title.modulate.a = 0.0
