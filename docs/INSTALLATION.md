# Installation guide

This guide describes the current code snapshot. The PC service is Linux-oriented and the Android app is built separately.

## 1. Prepare the Linux PC

Install Python 3, venv support, ADB, and the system utilities used by the daemon. On Debian/Ubuntu, a starting point is:

```bash
sudo apt update
sudo apt install -y \
  python3 python3-venv python3-dev build-essential libevdev-dev \
  adb ydotool playerctl pulseaudio-utils libnotify-bin
```

Package names can vary by distribution. `pactl` is commonly provided by `pulseaudio-utils` even when the desktop runs PipeWire with its PulseAudio compatibility service.

Install and configure an NVIDIA driver that exposes NVML. The current service calls `pynvml.nvmlInit()` and requests GPU device index 0 during import; it does not currently have a CPU-only fallback.

Ensure the user running the service can access `/dev/uinput`. This may require loading the `uinput` kernel module and configuring a suitable system group/udev rule. Do not solve this by granting broad, permanent permissions to all users.

Install `ydotool` and ensure its daemon/permissions are configured for your distribution and desktop session. The service invokes `ydotool` as a command-line utility.

## 2. Install Python packages

From the repository root:

```bash
chmod +x pc-service/install.sh start.sh
./pc-service/install.sh
```

This creates `pc-service/.venv` and installs the runtime packages directly. No Python virtual environment or dependency lock/requirements file is stored in the repository.

## 3. Build and install the Android app

1. Install Android Studio and JDK 17.
2. Open the `android-app/` directory in Android Studio.
3. Allow Gradle to sync. The project is configured for Android Gradle Plugin 8.2.2, Kotlin Gradle plugin 1.9.22, compile SDK 34, and min SDK 28.
4. Enable Developer options and USB debugging on the Android phone.
5. Connect the phone over USB and accept the debugging authorization prompt.
6. Select the `app` run configuration and install it on the phone.

The app currently requests SMS send/receive/read, phone state, contacts, calling, and answer-call permissions. Android may restrict some permissions or call behavior depending on OS version, default dialer/role, device vendor, and distribution policy. Grant only what you intend to test.

## 4. Start the PC service and connect the phone

From the repository root:

```bash
./start.sh
```

The launcher waits for an ADB device, sets up the reverse port mapping for TCP 5577, and starts the Python daemon. Keep this terminal running.

Open **PC Hub** on the phone. The Android app should connect to `127.0.0.1:5577` through the ADB reverse mapping.

Useful checks:

```bash
adb devices
adb reverse --list
ss -ltn | grep 5577
```

The service should listen on `127.0.0.1:5577`, not on `0.0.0.0`.

## 5. Run the desktop SMS client

In a second terminal:

```bash
pc-service/.venv/bin/python pc-service/sms_gui.py
```

The GUI reads the same local SQLite database populated by the PC daemon. To populate it, first connect the phone and use the app's SMS/contacts synchronization controls.

## 6. Troubleshooting

- **Phone stays disconnected:** confirm `adb devices` shows the phone as `device`, not `unauthorized`; rerun `./start.sh`; check `adb reverse --list`.
- **Daemon fails at NVML initialization:** install/repair the NVIDIA driver and verify NVML is available. The current code assumes an NVIDIA GPU at index 0.
- **Daemon fails creating UInput:** verify the `uinput` kernel module is loaded and the service user has permission to access `/dev/uinput`.
- **Mouse movement does not work:** install/configure `ydotool` for the active desktop session and verify the command works from the same user account.
- **No media controls:** ensure the player exposes MPRIS and `playerctl -l` lists it.
- **No audio controls:** verify `pactl info` works and the PulseAudio/PipeWire Pulse service is running.
- **SMS does not send:** verify Android SMS permission, SIM selection, phone connectivity, and carrier service. The PC app's queue status is not a carrier delivery confirmation.

## Data location

SMS, contacts, and SIM data are stored in plaintext SQLite at `~/.local/share/phonepchub/sms.db`. Back it up only to a location you trust, and delete it securely when no longer needed.
