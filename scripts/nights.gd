class_name Nights
## The five nights. Change numbers here when a night is too hard.
##
## lanterns: which posts along the coast are standing (0 is far left)
## burn:     seconds one filling lasts
## ships:    [second the ship shows up, post it is heading for]

const LIST := [
	{
		"name": "Still water",
		"lanterns": [1, 2, 3],
		"burn": 34.0,
		"speed": 17.0,
		"ships": [[3.0, 2], [14.0, 1], [27.0, 3], [40.0, 2], [50.0, 1]],
	},
	{
		"name": "Herring fleet",
		"lanterns": [1, 2, 3, 4],
		"burn": 32.0,
		"speed": 18.0,
		"ships": [[3.0, 1], [8.0, 4], [21.0, 2], [30.0, 3], [41.0, 1], [48.0, 4], [58.0, 2]],
	},
	{
		"name": "Long shore",
		"lanterns": [0, 1, 2, 3, 4],
		"burn": 29.0,
		"speed": 19.0,
		"ships": [[3.0, 0], [9.0, 3], [18.0, 4], [27.0, 1], [33.0, 2], [44.0, 0],
				[52.0, 4], [61.0, 3], [70.0, 1]],
	},
	{
		"name": "Fog from the north",
		"lanterns": [0, 1, 2, 3, 4, 5],
		"burn": 27.0,
		"speed": 20.0,
		"fog": true,
		"ships": [[3.0, 5], [7.0, 1], [17.0, 3], [26.0, 0], [34.0, 4], [40.0, 2],
				[50.0, 5], [57.0, 1], [66.0, 0], [73.0, 3]],
	},
	{
		"name": "The storm",
		"lanterns": [0, 1, 2, 3, 4, 5],
		"burn": 24.0,
		"speed": 23.0,
		"gusts": 13.0,
		"ships": [[3.0, 0], [6.0, 5], [15.0, 2], [23.0, 4], [29.0, 1], [37.0, 3],
				[44.0, 5], [50.0, 0], [59.0, 2], [66.0, 4], [72.0, 1], [80.0, 3]],
	},
]


static func count() -> int:
	return LIST.size()


static func get_night(which: int) -> Dictionary:
	return LIST[clampi(which, 0, LIST.size() - 1)]


## Turns what happened in a night into a letter.
static func grade(saved: int, wrecked: int, total: int, burning: int, oil: float) -> String:
	var points := saved * 10 - wrecked * 6 + burning * 3 + int(oil / 25.0)
	var share := float(points) / float(total * 10)
	if wrecked == 0 and share >= 1.1:
		return "S"
	if share >= 0.9:
		return "A"
	if share >= 0.65:
		return "B"
	if share >= 0.35:
		return "C"
	return "D"
