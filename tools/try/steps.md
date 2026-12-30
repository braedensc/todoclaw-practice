# Playing Lantern

`sh tools/try/play.sh PLAN [SAVE]` plays a plan from `tools/try/plans/` in the real game, with real key and mouse events. It prints a log and leaves it, with a picture after every line of the plan (`003-hold.png` is after line 3), in `tools/try/.out/PLAN/`. **Look at the pictures, too**: the log says nothing about what is drawn. SAVE is `none`, `some` (A, B, C, D), `open` (C on nights 1 to 4) or `broken`; without it the grades of the last run stay. Seconds in the log are the night's own clock. Lanterns are numbered 1 to 6 from the left.

For something the steps don't name, write a file with one of these a line and give play.sh its path: `click TEXT` (a button that starts so), `tap KEY`, `hold KEY SECONDS` (space, e, escape, p, enter, up, down, left, right, w, a, s, d), `pad a|start [SECONDS]`, `stick X Y SECONDS`, `walk lantern N`, `walk barrel`, `walk X Y`, `wait SECONDS`, `tend [SECONDS]` (a simple keeper plays on), `dawn` (do nothing until the night is over).

## The steps

1. Run `sh tools/try/play.sh first-night none`, lines 1 to 8. Comes back: the title with only night 1 open. Night 1 starts with "oil 100", "safe 0 lost 0 of 5" and three dark lanterns (2, 3, 4). Holding Space at lantern 3 lights it (can 76), at lantern 2 too (can 52), each with a bar under it. Ship 1 gets past at 8.5s. Holding Space at the barrel fills the can to 100.
2. Same run, line 9. Comes back: the top line counts up to "safe 5 lost 0 of 5", lanterns 3 and 2 go out at about 36s and 38s, then "S", "5 of 5 ships got past, 0 on the rocks.", "3 still burning at dawn, 70 oil left in the can.", "Your best so far!" and the buttons Next night, This night again, Title.
3. Same run, lines 10 to 13. Comes back: "Next night" starts "Night 2: Herring fleet" with 7 ships and four lanterns. Escape shows Go on, Start the night again, Back to the title. On the title: night 1 has [S], night 2 is open, 3 to 5 are greyed out.
4. Run `sh tools/try/play.sh restart`. Comes back: the same title as at the end of step 3: the grade is still there.
5. Run `sh tools/try/play.sh controls none`. Comes back: A goes left, W up, D right, S down, the left arrow left, the stick up. E lights lantern 3 (can 76), ship 1 gets past it, the gamepad's A lights lantern 2 (can 52).
6. Run `sh tools/try/play.sh wrecks none`. Comes back: in `002-wait.png` the first ship lies on the rocks, the top line says "lost 1" and the whole picture has a faint red tint. With nothing done all 5 ships run on the rocks below their lanterns. Then "D", "0 of 5 ships got past, 5 on the rocks.", "100 oil left", buttons This night again and Title, no Next night. "This night again" starts night 1 from zero. Back on the title: [D], night 2 still greyed out.
7. Run `sh tools/try/play.sh pause none`. Comes back: Escape stops everything: after 8 seconds more the clock still says 5.4s and the ship has not moved. P goes on. The gamepad's Start pauses too. "Start the night again" gives 0.0s and no ships. "Go on" closes the menu and the night runs.
8. Run `sh tools/try/play.sh grades some`, lines 1 to 4. Comes back: the title shows [A] [B] [C] [D], night 5 greyed out. Arrow down and Enter start "Night 2: Herring fleet", and Back to the title returns.
9. Same run, lines 5 to 10. Comes back: a click on night 5 does nothing. Night 4 starts "Fog from the north" with 10 ships and six lanterns; in the picture the ships have a pale circle of fog and no thin line to a lantern. Back to the title keeps the grades. Quit ends the game.
10. Run `sh tools/try/play.sh storm open`. Comes back: night 5 is open. "A gust!" comes up every 13 seconds (13s, 26s, 39s and on), and at 13s it blows lantern 1 out. In `003-tend.png` the ship that is coming in has a thin line to its lantern. All 12 get past: "A", "2 still burning at dawn, 70 oil left".
11. Run `sh tools/try/play.sh restart broken`. Comes back: the game starts anyway, with no grades and only night 1 open. The log ends with a warning "Could not read user://best.cfg".
12. Run `sh tools/try/play.sh wrecks some`. Comes back: the same night ends in "D" without "Your best so far!", and the title still shows [A] for night 1: a worse night doesn't replace a better grade.

May differ each time: nothing in the log; in the pictures nothing that matters.
