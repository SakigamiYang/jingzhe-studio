import AppKit

final class Launcher: NSObject, NSApplicationDelegate {
    private let server = Process()
    private var address: URL?
    private var quitting = false

    func applicationDidFinishLaunching(_ notification: Notification) {
        let menu = NSMenu()
        let main = menu.addItem(withTitle: "Jingzhe Studio", action: nil, keyEquivalent: "")
        let actions = NSMenu()
        actions.addItem(withTitle: "打开工作室", action: #selector(showStudio), keyEquivalent: "o").target = self
        actions.addItem(.separator())
        actions.addItem(withTitle: "退出 Jingzhe Studio", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        main.submenu = actions
        NSApp.mainMenu = menu

        let root = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("playground/jingzhe-studio")
        server.currentDirectoryURL = root
        server.executableURL = root.appendingPathComponent(".venv/bin/python")
        server.arguments = ["-u", "-m", "streamlit", "run", "app.py", "--server.headless=true", "--server.address=127.0.0.1"]
        let output = Pipe()
        server.standardOutput = output
        server.terminationHandler = { _ in
            DispatchQueue.main.async {
                if !self.quitting { self.fail("本地服务已停止，请检查项目依赖或端口。") }
            }
        }
        do { try server.run() }
        catch { fail("无法从 \(root.path) 启动。\n\(error.localizedDescription)"); return }

        // Streamlit reports its actual port after binding, including fallback ports.
        Task { @MainActor in
            do {
                for try await line in output.fileHandleForReading.bytes.lines {
                    if self.address == nil, line.contains("URL:"),
                       let raw = line.split(separator: " ").last,
                       let url = URL(string: String(raw)), url.scheme == "http",
                       url.host == "127.0.0.1", url.port != nil {
                        self.address = url
                        self.showStudio()
                    }
                }
            } catch {
                if !self.quitting { self.fail(error.localizedDescription) }
            }
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 45) {
            if self.address == nil && !self.quitting { self.fail("等待本地服务启动超时。") }
        }
    }

    @objc func showStudio() {
        if let url = address { NSWorkspace.shared.open(url) }
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        showStudio()
        return true
    }

    private func fail(_ message: String) {
        quitting = true
        let alert = NSAlert()
        alert.messageText = "Jingzhe Studio"
        alert.informativeText = message
        alert.runModal()
        NSApp.terminate(nil)
    }

    func applicationWillTerminate(_ notification: Notification) {
        quitting = true
        if server.isRunning { server.terminate() }
    }
}

let app = NSApplication.shared
let launcher = Launcher()
app.delegate = launcher
app.setActivationPolicy(.regular)
app.run()
