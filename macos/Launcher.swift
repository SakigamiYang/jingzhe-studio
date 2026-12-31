import AppKit
import WebKit

@MainActor
final class Launcher: NSObject, NSApplicationDelegate, NSWindowDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate {
    private var window: NSWindow!
    private var web: WKWebView!
    private var downloads: [ObjectIdentifier: (temporary: URL, destination: URL)] = [:]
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
        let edit = NSMenu(title: "编辑")
        for (title, action, key) in [
            ("撤销", "undo:", "z"), ("重做", "redo:", "Z"), ("剪切", "cut:", "x"),
            ("复制", "copy:", "c"), ("粘贴", "paste:", "v"), ("全选", "selectAll:", "a")
        ] {
            edit.addItem(withTitle: title, action: Selector(action), keyEquivalent: key)
        }
        menu.addItem(withTitle: "编辑", action: nil, keyEquivalent: "").submenu = edit
        let windows = NSMenu(title: "窗口")
        windows.addItem(withTitle: "最小化", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
        windows.addItem(withTitle: "关闭", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        menu.addItem(withTitle: "窗口", action: nil, keyEquivalent: "").submenu = windows
        NSApp.mainMenu = menu

        window = NSWindow(contentRect: NSMakeRect(0, 0, 1180, 800),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable],
                          backing: .buffered, defer: false)
        window.title = "Jingzhe Studio"
        window.minSize = NSSize(width: 760, height: 540)
        window.isReleasedWhenClosed = false
        window.delegate = self
        window.center()
        window.setFrameAutosaveName("JingzheStudio")
        web = WKWebView(frame: .zero)
        web.navigationDelegate = self
        web.uiDelegate = self
        window.contentView = web
        web.loadHTMLString("""
            <meta charset="utf-8"><style>body{display:grid;place-items:center;background:#fffcf6;
            color:#704431;font:18px system-ui}</style>正在启动惊蛰工作室…
            """, baseURL: nil)
        showStudio()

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
                        self.web.load(URLRequest(url: url))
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
        if window.isMiniaturized { window.deminiaturize(nil) }
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        showStudio()
        return true
    }

    func windowWillClose(_ notification: Notification) {
        NSApp.terminate(nil)
    }

    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.beginSheetModal(for: window) { result in
            completionHandler(result == .OK ? panel.urls : nil)
        }
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { decisionHandler(.cancel); return }
        let local = url.scheme == "http" && url.host == "127.0.0.1" && url.port == address?.port
        if url.scheme == "about" || url.scheme == "data" || url.scheme == "blob" || local {
            decisionHandler(action.shouldPerformDownload ? .download : .allow)
        } else {
            if action.navigationType == .linkActivated && ["http", "https"].contains(url.scheme ?? "") {
                NSWorkspace.shared.open(url)
            }
            decisionHandler(.cancel)
        }
    }

    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                 for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if action.targetFrame == nil {
            webView.startDownload(using: action.request) { $0.delegate = self }
        }
        return nil
    }

    func webView(_ webView: WKWebView, decidePolicyFor response: WKNavigationResponse,
                 decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        let disposition = (response.response as? HTTPURLResponse)?.value(forHTTPHeaderField: "Content-Disposition")
        let attachment = disposition?.lowercased().hasPrefix("attachment") == true
        decisionHandler(attachment || !response.canShowMIMEType ? .download : .allow)
    }

    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) {
        download.delegate = self
    }

    func webView(_ webView: WKWebView, navigationResponse: WKNavigationResponse, didBecome download: WKDownload) {
        download.delegate = self
    }

    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse,
                  suggestedFilename: String, completionHandler: @escaping (URL?) -> Void) {
        let panel = NSSavePanel()
        panel.nameFieldStringValue = suggestedFilename
        panel.beginSheetModal(for: window) { result in
            guard result == .OK, let url = panel.url else { completionHandler(nil); return }
            // WebKit requires a fresh path. Preserve the previous file until the download succeeds.
            let temp = url.deletingLastPathComponent().appendingPathComponent(".jingzhe-" + UUID().uuidString)
            self.downloads[ObjectIdentifier(download)] = (temp, url)
            completionHandler(temp)
        }
    }

    func downloadDidFinish(_ download: WKDownload) {
        guard let file = downloads.removeValue(forKey: ObjectIdentifier(download)) else { return }
        do {
            let fm = FileManager.default
            if fm.fileExists(atPath: file.destination.path) {
                _ = try fm.replaceItemAt(file.destination, withItemAt: file.temporary)
            } else {
                try fm.moveItem(at: file.temporary, to: file.destination)
            }
        } catch {
            try? FileManager.default.removeItem(at: file.temporary)
            NSAlert(error: error).runModal()
        }
    }

    func download(_ download: WKDownload, didFailWithError error: Error, resumeData: Data?) {
        guard let file = downloads.removeValue(forKey: ObjectIdentifier(download)) else { return }
        try? FileManager.default.removeItem(at: file.temporary)
        if !quitting { NSAlert(error: error).runModal() }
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
        web.stopLoading()
        for file in downloads.values { try? FileManager.default.removeItem(at: file.temporary) }
        if server.isRunning {
            server.terminate()
            for _ in 0..<30 where server.isRunning { Thread.sleep(forTimeInterval: 0.1) }
            if server.isRunning { kill(server.processIdentifier, SIGKILL) }
        }
    }
}

MainActor.assumeIsolated {
    let app = NSApplication.shared
    let launcher = Launcher()
    app.delegate = launcher
    app.setActivationPolicy(.regular)
    withExtendedLifetime(launcher) { app.run() }
}
