# PC Phone Hub

PC Phone Hub is a small Android-to-Linux companion project. It pairs an Android phone with a Linux desktop over a USB-connected Android Debug Bridge (ADB) reverse TCP tunnel. The Android app provides a landscape control surface; the Linux service supplies desktop integration and a local SMS/contacts store.

> **Project status:** This repository documents the code in the supplied project snapshot. It is an early, single-device implementation rather than a packaged product. See [current functionality and limitations](docs/FEATURES.md) before relying on any feature.

## What it currently does

- **PC status:** streams CPU utilization, CPU package temperature when available, NVIDIA GPU utilization/temperature, RAM utilization, and local/public IP information to the phone.
- **Touchpad:** sends pointer movement, tap/click, right-click, and two-finger scroll commands from the phone to the Linux desktop.
- **Media:** reads MPRIS-compatible player metadata/artwork through `playerctl` and sends play/pause, next, and previous commands.
- **Audio:** reads and changes the default PulseAudio/PipeWire sink volume and switches the default output device.
- **SMS and contacts:** reads SMS history, receives SMS broadcasts, synchronizes contacts and SIM details to the PC, and queues SMS messages composed in the desktop GUI for sending through the phone.
- **Calls:** displays incoming-call notifications on the PC and contains Android call helper code for call actions.
- **Desktop SMS client:** provides a PySide6 conversation/contact interface with light, dark, and automatic themes.

Some controls are incomplete; in particular, drag-to-select is currently a no-op on the Linux service side. The project also assumes an NVIDIA GPU and Linux input/audio tooling in its current implementation. See [FEATURES.md](docs/FEATURES.md).

## Architecture

```text
┌──────────────────────────┐       ADB reverse TCP 5577       ┌───────────────────────────┐
│ Android app              │◄────────────────────────────────►│ Linux PC service           │
│ Kotlin / Android SDK     │    newline-delimited JSON/TCP    │ Python sensor_daemon.py    │
│                          │                                  │                           │
│ - Touchpad UI            │                                  │ - CPU / GPU / RAM metrics  │
│ - Media & volume UI      │                                  │ - ydotool / uinput input   │
│ - SMS / contacts / SIM   │                                  │ - playerctl / pactl audio  │
│ - Phone/call receivers   │                                  │ - SMS / contacts handlers  │
└──────────────────────────┘                                  └─────────────┬─────────────┘
                                                                          │
                                                        ┌─────────────────┴────────────┐
                                                        │                              │
                                               ┌────────▼────────┐          ┌─────────▼────────┐
                                               │ SQLite store    │          │ PySide6 desktop  │
                                               │ ~/.local/share/ │◄────────►│ SMS client       │
                                               │ phonepchub/     │          │ sms_gui.py       │
                                               └─────────────────┘          └──────────────────┘
```

The PC daemon listens only on `127.0.0.1:5577`. `start.sh` configures `adb reverse tcp:5577 tcp:5577`, allowing the phone app to connect to the PC-side service through the USB debugging channel. The protocol is newline-delimited JSON over a TCP socket; it is not an Internet-facing API.

More detail: [architecture and protocol](docs/ARCHITECTURE.md).

## Requirements

### Linux PC

- A recent Linux desktop session.
- Python 3.10+ and `python3-venv`.
- Android Platform Tools (`adb`).
- NVIDIA proprietary driver/NVML support for the current GPU telemetry implementation.
- `ydotool`, `playerctl`, `pactl`, and `notify-send`.
- Access to `/dev/uinput` for scroll input injection; appropriate permissions may need to be configured by the administrator.
- A PulseAudio- or PipeWire-Pulse-compatible audio server for volume/output controls.

The Python setup script installs the project's Python packages into a local `.venv`. It does not install Linux system tools or GPU drivers.

### Android phone

- Android 9 (API 28) or newer, matching the app's `minSdk`.
- USB debugging enabled and the phone authorized for ADB on the PC.
- Install/build support through Android Studio (Android Gradle Plugin 8.2.2, Kotlin Gradle plugin 1.9.22, JDK 17, Android SDK 34).
- Grant only the Android permissions needed for the features you intend to use. SMS, contacts, phone state, and call-related permissions are sensitive.

## Installation

See the step-by-step [installation guide](docs/INSTALLATION.md). In brief:

1. Install the Linux system tools and Android Platform Tools.
2. Run `pc-service/install.sh` to create the local Python environment and install Python packages.
3. Open `android-app/` in Android Studio, allow Gradle sync, and build/install the `app` module on the phone.
4. Enable USB debugging, connect and authorize the phone, then run `./start.sh` from the repository root.
5. Launch PC Hub on the phone. The app should show a connected status when the service is running.

To open the desktop SMS client separately:

```bash
pc-service/.venv/bin/python pc-service/sms_gui.py
```

## Data and privacy

- SMS messages, contacts, and SIM metadata are stored in a local SQLite database at `~/.local/share/phonepchub/sms.db`.
- The database is not encrypted by this application. Protect the Linux user account and its backups accordingly.
- The Android app requests access to SMS, contacts, phone state, and calling capabilities. Review Android permission prompts carefully.
- The PC service binds to loopback and is intended to be reached through ADB reverse. Do **not** change it to listen on a public or untrusted network without adding authentication, transport security, and a threat model.
- The service periodically queries `https://api.ipify.org` to display the public IP address.
- Do not commit local databases, signing keys, credentials, personal phone data, or machine-specific configuration.

## Repository layout

```text
.
├── android-app/       # Android application (Kotlin and Android resources)
├── pc-service/        # Linux Python service, SQLite store, and desktop SMS GUI
├── docs/              # Architecture, installation, and feature notes
├── start.sh           # ADB reverse + PC service launcher
└── .gitignore
```

## Known limitations

- The PC telemetry code initializes NVML and selects NVIDIA GPU 0 at import time; an NVIDIA GPU with working driver/NVML is currently required.
- The Linux service currently implements drag start/end as no-ops.
- `start.sh` uses USB ADB reverse; Wi-Fi pairing and remote Internet access are not implemented.
- There is no automated test suite in the supplied snapshot. Validate on a test phone and desktop before daily use.
- Android target SDK is currently API 28. Review and update platform compatibility, permission handling, and Play distribution requirements before publishing an app build.

## License

No license is currently included. Unless a license is added by the copyright holder, the source is publicly viewable but standard copyright restrictions still apply.
