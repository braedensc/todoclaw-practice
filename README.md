# Lantern

A little game about a keeper on a dark coast. Ships come in from the north, and
you have to have the right lantern burning before they are close, or they end up
on the rocks. Your oil can holds four lightings. There are five nights and you
get a grade after each one.

I made it over a few months of evenings, mostly because I wanted to finish one
game for once.

## What you need

Godot 4.8 (the normal one, not the .NET one). Nothing else.

## Running it

Open the folder in the Godot editor and press F5. Or from a terminal:

    godot --path . --import      # only the first time
    godot --path .

## Playing

| | keyboard | gamepad |
|---|---|---|
| run | arrows or WASD | left stick |
| light / fill (hold) | Space or E | A |
| pause | Esc or P | Start |

* Stand at a lantern and hold the button to light it. That takes a quarter of
  the can.
* A lantern burns for a while and then goes out. The little bar under it shows
  how long it has left.
* Fill the can at the barrel next to your hut. A full can makes you a bit slower.
* The thin line under a ship shows which lantern it is steering by. In fog you
  don't get the line.
* In the storm, gusts blow lanterns out.

A night opens the next one if you get at least a C.

## Grades

Ships that get past count most, wrecks cost you. Lanterns still burning at dawn
and oil left in the can give a little extra. An S needs every ship safe and some
of those extras.

The best grade of each night is kept in `best.cfg` in Godot's user folder
(`~/.local/share/godot/app_userdata/Lantern/` on Linux,
`%APPDATA%\Godot\app_userdata\Lantern\` on Windows). Delete the file to start over.

## Trying it without playing

On Linux, a script can play the game and take pictures:

    sh tools/try/set-up.sh       # gets Godot into tools/try/, needs xvfb
    sh tools/try/play.sh first-night none

`tools/try/steps.md` says what should come out. It uses its own user folder, so
your `best.cfg` stays as it is.

## Builds

Pushing a tag like `v1.2` makes GitHub Actions export Windows, Mac and Linux
builds and hang them on the release. The Mac one is not signed, so you have to
right-click and Open the first time.

## Things I might do

* sounds, if I ever learn how
* a sixth night
* tests (I could not work out how to do them here)
