import XCTest

/// Plays through the app as a person does, by what stands on the screen. After each step it takes a picture, and writes down what it found there.
final class PlayTests: XCTestCase {
    private let app = XCUIApplication()
    private let out = URL(fileURLWithPath: ProcessInfo.processInfo.environment["OUT"] ?? "/tmp/pocket-out")
    private var number = 0
    private var log = "What the player did, and what stood on the screen after it. Places are left, top, width and height.\n"

    func testPlay() throws {
        continueAfterFailure = true
        app.launch()
        step("Open the app") {}
        step("Press Toothbrush") { press("Toothbrush, not packed") }
        step("Press Passport") { press("Passport, not packed") }
        step("Press Passport once more") { press("Passport, packed") }
        step("Write \"  Sun hat \" and press Add") { write("  Sun hat "); press("Add") }
        step("Press Add with nothing in the field") { press("Add") }
        step("Write \"charger\", which is there, and press Add") { write("charger"); press("Add") }
        step("Take that word out, write \"Book\" and press the return key") { clear(); write("Book\n") }
        step("Turn on \"Only what is missing\"") { turnOnlyMissing() }
        step("Press Charger, which is missing") { press("Charger, not packed") }
        step("Turn \"Only what is missing\" off") { turnOnlyMissing() }
        step("Press Remove at Passport") { press("Remove Passport") }
        step("Close the app and open it again") { app.terminate(); app.launch() }
        step("Press Unpack all") { press("Unpack all") }
        let long = "The long blue charging cable for the old camera and its spare plug"
        step("Press Charger") { press("Charger, not packed") }
        step("Press Remove at Charger, which is packed") { press("Remove Charger") }
        step("Press \"Put it back\"") { press("Put it back") }
        step("Turn on \"Only what is missing\"") { turnOnlyMissing() }
        step("Press Remove at Sun hat") { press("Remove Sun hat") }
        step("Press \"Put it back\"") { press("Put it back") }
        step("Turn \"Only what is missing\" off") { turnOnlyMissing() }
        step("Press Remove at Book") { press("Remove Book") }
        step("Press Remove at Toothbrush") { press("Remove Toothbrush") }
        step("Press Add with nothing in the field") { press("Add") }
        step("Press Sun hat, which packs it") { press("Sun hat, not packed") }
        step("Press Remove at Sun hat") { press("Remove Sun hat") }
        step("Press Charger, which unpacks it") { press("Charger, packed") }
        step("Press Remove at Charger, the last thing") { press("Remove Charger") }
        step("Press \"Put it back\"") { press("Put it back") }
        step("Close the app and open it again") { app.terminate(); app.launch() }
        step("Write a very long name and press the return key") { write(long + "\n") }
        step("Press Remove at the very long name") { press("Remove \(long)") }
        step("Write \"Socks\" and press the return key") { write("Socks\n") }
        step("Press Charger") { press("Charger, not packed") }
        step("Press Remove at Socks") { press("Remove Socks") }
        step("Press Unpack all") { press("Unpack all") }
        try log.write(to: out.appendingPathComponent("log.txt"), atomically: true, encoding: .utf8)
    }

    private func press(_ name: String) {
        let button = app.buttons[name]
        if button.waitForExistence(timeout: 5) { button.tap() } else { log += "   There is no button \"\(name)\".\n" }
    }

    private func write(_ text: String) {
        let field = app.textFields.firstMatch
        field.tap()
        field.typeText(text)
    }

    private func clear() {
        let field = app.textFields.firstMatch
        let many = (field.value as? String)?.count ?? 0
        field.tap()
        field.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: many))
    }

    private func turnOnlyMissing() {
        let toggle = app.switches["Only what is missing"].firstMatch
        toggle.coordinate(withNormalizedOffset: CGVector(dx: 0.93, dy: 0.5)).tap()
    }

    private func step(_ what: String, _ act: () -> Void) {
        number += 1
        log += "\n\(number). \(what)\n"
        act()
        Thread.sleep(forTimeInterval: 1.2)
        let name = String(format: "%02d.png", number)
        try? app.screenshot().pngRepresentation.write(to: out.appendingPathComponent(name))
        for (kind, found) in [("text", app.staticTexts), ("button", app.buttons), ("field", app.textFields), ("switch", app.switches)] {
            for one in found.allElementsBoundByIndex where one.exists && !one.label.isEmpty || kind == "field" && one.exists {
                let at = one.frame
                let value = (one.value as? String).map { $0.isEmpty ? "" : " = \"\($0)\"" } ?? ""
                let off = one.isEnabled ? "" : ", can't be pressed"
                log += "   \(kind) \"\(one.label)\"\(value) at \(Int(at.minX)),\(Int(at.minY)) \(Int(at.width))x\(Int(at.height))\(off)\n"
            }
        }
    }
}
