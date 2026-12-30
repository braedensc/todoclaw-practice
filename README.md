# Pocket

A small packing list for the iPhone. Two of us use it before a trip: a tap says that a thing is in the bag, and the list stays on the phone.

## Where things are

- `pocket/Sources/Bag.swift`: the list, and how the phone keeps it (UserDefaults)
- `pocket/Sources/PocketApp.swift`: the one screen (SwiftUI)
- `pocket/Play/PlayTests.swift`: a player. It goes through the app by what stands on the screen, takes a picture after each step, and writes down what it found
- `pocket/steps.md`: the same steps in words, and what has to come back. A change that alters what people see changes both
- `pocket/project.yml`: XcodeGen makes the Xcode project out of it

## How it is built and tried

It needs a Mac with Xcode 16 or newer:

    sh pocket/play.sh out

builds the app, opens it in a simulator, plays through it, and leaves the pictures and `log.txt` in `out`. If it doesn't build, `failed.txt` there says why. GitHub does the same for every pull request, on a Mac of its own (the job `Play the app`, about ten minutes). There are no other tests.

## How it reaches the phones

Mirja puts it onto both phones from Xcode when she feels like it.

## Things that catch people out

- iOS 17 and newer. No packages: only what comes with SwiftUI.
- A word counts as there already, whatever its capital letters.
- The player finds buttons by their label for VoiceOver, like `Passport, not packed`. A button without a clear label can't be pressed by it, and not by somebody who can't see.
