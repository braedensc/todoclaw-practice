import Foundation

/// One thing that goes into the bag.
struct Thing: Identifiable, Codable, Equatable {
    var id = UUID()
    var name: String
    var packed = false
}

/// The list. It is kept on the phone, so it is still there when the app opens again.
final class Bag: ObservableObject {
    @Published private(set) var things: [Thing] { didSet { keep() } }
    @Published private(set) var says = ""
    private let store = UserDefaults.standard

    init() {
        if let data = store.data(forKey: "things"), let kept = try? JSONDecoder().decode([Thing].self, from: data) {
            things = kept
        } else {
            things = ["Toothbrush", "Charger", "Passport"].map { Thing(name: $0) }
        }
    }

    var packed: Int { things.filter(\.packed).count }

    /// Puts one more thing at the end of the list. False, and a sentence, if it can't.
    func add(_ text: String) -> Bool {
        let name = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !name.isEmpty else {
            says = "Write a name first."
            return false
        }
        guard !things.contains(where: { $0.name.lowercased() == name.lowercased() }) else {
            says = "\(name) is in the list already."
            return false
        }
        things.append(Thing(name: name))
        says = ""
        return true
    }

    func turn(_ thing: Thing) {
        guard let at = things.firstIndex(where: { $0.id == thing.id }) else { return }
        things[at].packed.toggle()
    }

    func remove(_ thing: Thing) {
        things.removeAll { $0.id == thing.id }
    }

    func unpack() {
        for at in things.indices { things[at].packed = false }
    }

    private func keep() {
        if let data = try? JSONEncoder().encode(things) { store.set(data, forKey: "things") }
    }
}
