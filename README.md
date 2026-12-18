# PC Phone Hub

PC Phone Hub is an Android-to-Linux desktop companion. The Android app provides a landscape control surface for PC telemetry, touchpad input, media and audio controls, and phone messaging/contact synchronization. The Linux service integrates with desktop input/audio/media tooling and stores synchronized phone data locally.

> **Project status:** This is an early, single-device implementation. The documentation describes the current source snapshot; it does not imply that every feature has been validated across devices.

## Current functionality

- PC telemetry: CPU utilization/temperature where available, NVIDIA GPU utilization/temperature, RAM utilization, and local/public IP information.
- Touchpad: pointer movement, tap/left click, right click, and two-finger scrolling.
- Media: MPRIS player metadata and play/pause, next, and previous controls through `playerctl`.
- Audio: read/change default sink volume and switch output devices through `pactl`.
- SMS and contacts: SMS history synchronization, incoming SMS handling, contacts and SIM metadata synchronization, and desktop-composed SMS requests forwarded to the phone.
- Calls: incoming-call notifications and Android-side helper functions.
- Desktop SMS client: PySide6 conversations/contact interface with light, dark, and automatic themes.

Some controls remain incomplete. Drag-to-select is currently a no-op on the Linux service side. The PC daemon also assumes NVIDIA NVML support and Linux input/audio tooling.

## Architecture

```text
Android app (Kotlin)
    | ADB reverse TCP 5577
    | newline-delimited JSON over TCP
Linux service (Python: sensor_daemon.py)
    |-- CPU/GPU/RAM telemetry
    |-- ydotool / uinput input integration
    |-- playerctl media and pactl audio integration
    |-- SMS/contact/SIM synchronization
    |
    +-- SQLite store (~/.local/share/phonepchub/sms.db)
            ^
            |
       PySide6 desktop SMS client (sms_gui.py)
```

The daemon listens on `127.0.0.1:5577`. The launcher configures `adb reverse tcp:5577 tcp:5577`, so the phone reaches the PC service through the authorized USB debugging connection. The protocol is newline-delimited JSON over TCP and is not intended to be exposed to a network.

See [Architecture](docs/ARCHITECTURE.md) for protocol and component details.

## Requirements

### Linux PC

- Linux desktop session, Python 3.10+, and `python3-venv`.
- Android Platform Tools (`adb`).
- NVIDIA driver/NVML support for the current GPU telemetry implementation.
- `ydotool`, `playerctl`, `pactl`, and `notify-send`.
- Access to `/dev/uinput` for scroll input injection.
- PulseAudio or PipeWire with PulseAudio compatibility for audio controls.

### Android phone / build environment

- Android 9 (API 28) or newer.
- USB debugging enabled and authorized on the PC.
- Android Studio, JDK 17, Android SDK 34; Android Gradle Plugin 8.2.2 and Kotlin Gradle plugin 1.9.22.

## Installation

1. Install Linux system dependencies (see [Installation Guide](docs/INSTALLATION.md)).
2. From the repository root, run `./pc-service/install.sh`. This creates a local `pc-service/.venv` and installs Python packages.
3. Open `android-app/` in Android Studio, sync Gradle, and install the `app` module on the phone.
4. Connect the phone over USB, enable USB debugging, and authorize the PC.
5. Run `./start.sh` from the repository root, then launch PC Hub on the phone.
6. To run the desktop SMS client separately: `pc-service/.venv/bin/python pc-service/sms_gui.py`.

See [Installation](docs/INSTALLATION.md) for complete instructions and troubleshooting.

## Privacy and security

- SMS messages, contacts, and SIM metadata are stored in plaintext SQLite at `~/.local/share/phonepchub/sms.db`; the application does not encrypt this database.
- Android permissions include sensitive SMS, contacts, phone-state, and calling capabilities. Grant only what you intend to use.
- The PC daemon binds to loopback and relies on ADB USB authorization. Do not expose it on a public/untrusted interface without authentication, transport security, and a threat model.
- The daemon queries `https://api.ipify.org` to display the public IP.
- Never commit local databases, personal phone data, signing keys, credentials, or machine-specific settings.

## Repository layout

- `android-app/`: Android Kotlin application and resources.
- `pc-service/`: Linux Python daemon, SQLite store, and PySide6 desktop client.
- `docs/`: architecture, installation, and current feature notes.
- `start.sh`: ADB reverse setup and PC service launcher.

## Known limitations

- NVIDIA NVML is initialized unconditionally; systems without a supported NVIDIA GPU may fail to start the service.
- Drag start/end commands are currently no-ops on the PC side.
- USB/ADB transport only; no Wi-Fi pairing, TLS, or Internet relay.
- One active phone connection at a time.
- The protocol has no application-level authentication or encryption.
- SMS queue status is not a carrier delivery receipt.
- Android API/permission compatibility should be reviewed for newer Android releases.
- No automated test suite is included in this source snapshot.

## License

No license is included. Public visibility does not grant permission to reuse, modify, or distribute the source. Add a license only after choosing the terms you want.
