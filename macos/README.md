# Jingzhe Studio launcher

Complete the project setup in the main README at `~/playground/jingzhe-studio`.
From the repository root, build a local app with the macOS command line tools:

```sh
app="output/launcher/Jingzhe Studio.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
swiftc -O macos/Launcher.swift -o "$app/Contents/MacOS/Jingzhe"
cp macos/Info.plist "$app/Contents/"
cp macos/Jingzhe.icns "$app/Contents/Resources/"
codesign --force --sign - "$app"
codesign --verify --strict "$app"
open -R "$app"
```

Quit any existing launcher before dragging the app into Applications.
This local build uses the checkout and its virtual environment at runtime.
