import SwiftUI
import UIKit

struct SettingsView: View {

    var isOnboarding = false

    @Environment(Connection.self) private var connection
    @Environment(AppLockCoordinator.self) private var lock

    @State private var url = ""
    @State private var passcode = ""
    @State private var status: String?
    @State private var testing = false
    @State private var reportStatus: String?
    @State private var providerRows: [ProviderCredential] = []
    @State private var selectedProvider = "groq"
    @State private var customProviderName = ""
    @State private var providerKey = ""
    @State private var providerEndpoint = ""
    @State private var providerModel = ""
    @State private var providerProtocol = "openai"
    @State private var showProviderKey = false
    @State private var providerStatus: String?
    @State private var providerBusy = false
    @AppStorage(DeviceReporter.deviceNameKey) private var deviceName = ""

    var body: some View {
        Form {
            Section {
                TextField("https://dhruv-ai.your-tailnet.ts.net", text: $url)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                    .keyboardType(.URL)
                SecureField(connection.isConfigured ? "Passcode (blank keeps the saved one)" : "Passcode",
                            text: $passcode)
                Button(testing ? "Testing…" : "Save and test") {
                    Task { await saveAndTest() }
                }
                .disabled(testing || url.trimmingCharacters(in: .whitespaces).isEmpty)
                if let status {
                    Text(status).font(.subheadline)
                }
            } header: {
                Text("Server")
            } footer: {
                Text("Your Funnel URL, or http://dhruv-ai:8000 over Tailscale. The passcode is JARVIS_PASSCODE from the host's .env; it's kept in this phone's Keychain and never leaves it except to Jarvis.")
            }

            if connection.isConfigured {
                Section {
                    TextField("Name", text: $deviceName, prompt: Text("iPhone"))
                    Button("Report now") { Task { await reportNow() } }
                    if let reportStatus {
                        Text(reportStatus).font(.caption.monospaced())
                    }
                    if let last = DeviceReporter.lastReportAt {
                        LabeledContent("Last report", value: last.formatted(date: .abbreviated, time: .shortened))
                    }
                } header: {
                    Text("This phone")
                } footer: {
                    Text("Battery, power mode, network and free space — nothing that needs a permission. Sent when the app opens (at most every 30 minutes) and whenever a Shortcuts automation runs \"Report to Jarvis\".")
                }

                Section {
                    Toggle("Lock with \(lock.biometry.displayName)", isOn: Binding(
                        get: { lock.isEnabled },
                        set: { lock.isEnabled = $0 }
                    ))
                } header: {
                    Text("Security")
                } footer: {
                    Text("Approving a dangerous action always asks for Face ID, whether or not this is on.")
                }

                Section {
                    Picker("Provider", selection: $selectedProvider) {
                        ForEach(providerChoices.indices, id: \.self) { index in
                            Text(providerChoices[index].name).tag(providerChoices[index].id)
                        }
                    }
                    if selectedProvider == "custom" {
                        TextField("Provider name", text: $customProviderName)
                    }
                    Picker("API format", selection: $providerProtocol) {
                        Text("OpenAI-compatible").tag("openai")
                        Text("Gemini").tag("gemini")
                        Text("Anthropic").tag("anthropic")
                        Text("Hugging Face").tag("huggingface")
                        Text("Kaggle").tag("kaggle")
                        Text("Custom").tag("custom")
                    }
                    TextField("Model name", text: $providerModel)
                        .textInputAutocapitalization(.never).autocorrectionDisabled()
                    TextField("API base URL (optional)", text: $providerEndpoint)
                        .textInputAutocapitalization(.never).autocorrectionDisabled().keyboardType(.URL)
                    Group {
                        if showProviderKey { TextField("API key", text: $providerKey) }
                        else { SecureField("API key", text: $providerKey) }
                    }
                    Toggle("Show key as plain text", isOn: $showProviderKey)
                    Button(providerBusy ? "Testing…" : "Test key") { Task { await testProvider() } }
                        .disabled(providerBusy || providerKey.isEmpty)
                    Button(providerBusy ? "Saving…" : "Save provider") { Task { await saveProvider() } }
                        .disabled(providerBusy || providerKey.isEmpty || (selectedProvider == "custom" && customProviderName.isEmpty))
                    if let providerStatus { Text(providerStatus).font(.footnote).foregroundStyle(.secondary) }
                    ForEach(providerRows) { item in
                        VStack(alignment: .leading, spacing: 8) {
                            Toggle(isOn: Binding(get: { item.enabled }, set: { enabled in
                                Task { await changeProviderEnabled(item.provider, enabled: enabled) }
                            })) { VStack(alignment: .leading) { Text(item.name); Text(item.masked.isEmpty ? "No saved key" : item.masked).font(.caption).foregroundStyle(.secondary) } }
                            HStack {
                                Button("View") { Task { await revealProvider(item.provider) } }
                                Button("Copy") { Task { await copyProvider(item.provider) } }
                                Button("Clear", role: .destructive) { Task { await clearProvider(item.provider) } }
                            }.font(.footnote)
                        }
                    }
                } header: {
                    Text("AI provider keys")
                } footer: {
                    Text("Keys are encrypted on the Jarvis host. ChatGPT and Cursor subscriptions don’t automatically provide API keys or API credits. OpenAI-compatible providers can be routed when endpoint and model are supplied.")
                }

                Section("Siri and Shortcuts") {
                    Text("\"Hey Siri, ask Jarvis\" · \"What's next in Jarvis\" · \"Add a todo to Jarvis\" · \"Log my mood in Jarvis\"")
                        .font(.subheadline)
                    Text("For automations: Shortcuts › Automation › choose a trigger (arrive somewhere, connect a charger, a time of day) › add the \"Report to Jarvis\" action, and turn off \"Ask Before Running\".")
                        .font(.footnote)
                        .foregroundStyle(.secondary)
                }

                Section {
                    Button("Forget this server", role: .destructive) {
                        connection.forget()
                        url = ""
                        status = nil
                    }
                }
            }
        }
        .navigationTitle(isOnboarding ? "Connect to Jarvis" : "Settings")
        .onAppear { url = connection.serverURL; if connection.isConfigured { Task { await loadProviderSettings() } } }
    }

    /// Tests the typed values *before* saving them, so a typo never replaces a
    /// working configuration.
    private func saveAndTest() async {
        testing = true
        defer { testing = false }

        guard let base = ConnectionStore.normalise(url) else {
            status = "That doesn't look like an address."
            return
        }
        let typed = passcode.isEmpty ? nil : passcode
        guard let candidate = typed ?? ConnectionStore.storedPasscode else {
            status = "Enter the passcode."
            return
        }

        do {
            let summary = try await JarvisClient(baseURL: base, passcode: candidate).verify()
            try connection.save(serverURL: url, passcode: typed)
            passcode = ""
            url = connection.serverURL
            status = "Connected. \(summary.verdict)"
        } catch {
            status = error.localizedDescription
        }
    }

    private func reportNow() async {
        do {
            let metrics = try await DeviceReporter.report(via: "manual")
            reportStatus = metrics.keys.sorted().joined(separator: ", ")
        } catch {
            reportStatus = error.localizedDescription
        }
    }

    private var providerChoices: [(id: String, name: String)] {
        let common: [(id: String, name: String)] = [("groq", "Groq"), ("gemini", "Google Gemini"), ("huggingface", "Hugging Face"),
         ("kaggle", "Kaggle"), ("openrouter", "OpenRouter"), ("openai", "OpenAI API"),
         ("anthropic", "Anthropic"), ("deepseek", "DeepSeek"), ("mistral", "Mistral"),
         ("cerebras", "Cerebras"), ("together", "Together AI"), ("fireworks", "Fireworks AI"),
         ("cohere", "Cohere"), ("nvidia", "NVIDIA NIM"), ("cloudflare", "Cloudflare Workers AI"),
         ("github-models", "GitHub Models"), ("custom", "Custom provider…")]
        let known = Set(common.map(\.id))
        return common + providerRows.filter { !known.contains($0.provider) }
            .map { (id: $0.provider, name: "\($0.name) (saved)") }
    }

    private func loadProviderSettings() async {
        do {
            guard let client = ConnectionStore.client() else { return }
            let all = try await client.providerSettings()
            providerRows = all.values.sorted { $0.name.localizedCaseInsensitiveCompare($1.name) == .orderedAscending }
        } catch { providerStatus = error.localizedDescription }
    }

    private func saveProvider() async {
        providerBusy = true; defer { providerBusy = false }
        do {
            guard let client = ConnectionStore.client() else { throw JarvisError.notConfigured }
            let name = selectedProvider == "custom" ? customProviderName : (providerChoices.first { $0.id == selectedProvider }?.name ?? selectedProvider)
            let providerID = selectedProvider == "custom" ? customProviderName.lowercased().replacingOccurrences(of: "[^a-z0-9_-]+", with: "-", options: .regularExpression) : selectedProvider
            try await client.saveProvider(providerID, name: name, key: providerKey, endpoint: providerEndpoint,
                                          model: providerModel, protocolKind: providerProtocol)
            providerKey = ""; providerStatus = "Saved and encrypted on the Jarvis host."
            await loadProviderSettings()
        } catch { providerStatus = error.localizedDescription }
    }

    private func testProvider() async {
        providerBusy = true; defer { providerBusy = false }
        do {
            guard let client = ConnectionStore.client() else { throw JarvisError.notConfigured }
            let name = selectedProvider == "custom" ? customProviderName : (providerChoices.first { $0.id == selectedProvider }?.name ?? selectedProvider)
            let providerID = selectedProvider == "custom" ? customProviderName.lowercased().replacingOccurrences(of: "[^a-z0-9_-]+", with: "-", options: .regularExpression) : selectedProvider
            providerStatus = try await client.testProvider(providerID, name: name, key: providerKey,
                                                           endpoint: providerEndpoint, model: providerModel,
                                                           protocolKind: providerProtocol)
        } catch { providerStatus = error.localizedDescription }
    }

    private func changeProviderEnabled(_ provider: String, enabled: Bool) async {
        do { guard let client = ConnectionStore.client() else { throw JarvisError.notConfigured }; try await client.setProviderEnabled(provider, enabled: enabled); await loadProviderSettings() }
        catch { providerStatus = error.localizedDescription; await loadProviderSettings() }
    }

    private func revealProvider(_ provider: String) async {
        do { guard let client = ConnectionStore.client() else { throw JarvisError.notConfigured }; providerKey = try await client.revealProvider(provider); selectedProvider = provider; showProviderKey = true; providerStatus = "Key revealed in the editor." }
        catch { providerStatus = error.localizedDescription }
    }

    private func copyProvider(_ provider: String) async {
        do { guard let client = ConnectionStore.client() else { throw JarvisError.notConfigured }; UIPasteboard.general.string = try await client.revealProvider(provider); providerStatus = "Copied to clipboard." }
        catch { providerStatus = error.localizedDescription }
    }

    private func clearProvider(_ provider: String) async {
        do { guard let client = ConnectionStore.client() else { throw JarvisError.notConfigured }; try await client.clearProvider(provider); providerStatus = "Provider key cleared."; await loadProviderSettings() }
        catch { providerStatus = error.localizedDescription }
    }
}
