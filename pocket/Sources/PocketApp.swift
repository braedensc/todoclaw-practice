import SwiftUI

@main
struct PocketApp: App {
    @StateObject private var bag = Bag()

    var body: some Scene {
        WindowGroup { BagView().environmentObject(bag) }
    }
}

struct BagView: View {
    @EnvironmentObject private var bag: Bag
    @State private var name = ""
    @State private var onlyMissing = false

    private var shown: [Thing] { onlyMissing ? bag.things.filter { !$0.packed } : bag.things }

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("My bag").font(.largeTitle.bold())
            Text("\(bag.packed) of \(bag.things.count) packed").font(.headline).foregroundStyle(.secondary)
            if let removed = bag.removed {
                HStack {
                    Text(verbatim: "Removed \(removed.thing.name).")
                    Button("Put it back") { bag.putBack() }.buttonStyle(.bordered)
                }
            }
            HStack {
                TextField("One more thing", text: $name)
                    .textFieldStyle(.roundedBorder)
                    .autocorrectionDisabled()
                    .textInputAutocapitalization(.never)
                    .onSubmit(add)
                Button("Add", action: add).buttonStyle(.borderedProminent)
            }
            if !bag.says.isEmpty { Text(bag.says).foregroundStyle(.red) }
            Toggle("Only what is missing", isOn: $onlyMissing)
            List {
                ForEach(shown) { thing in
                    HStack {
                        Button { bag.turn(thing) } label: {
                            Label(thing.name, systemImage: thing.packed ? "checkmark.circle.fill" : "circle")
                        }
                        .accessibilityLabel("\(thing.name), \(thing.packed ? "packed" : "not packed")")
                        Spacer()
                        Button("Remove") { bag.remove(thing) }
                            .foregroundStyle(.red)
                            .accessibilityLabel("Remove \(thing.name)")
                    }
                    .buttonStyle(.borderless)
                }
            }
            .listStyle(.plain)
            Button("Unpack all") { bag.unpack() }.disabled(bag.packed == 0)
        }
        .padding()
    }

    private func add() {
        if bag.add(name) { name = "" }
    }
}
