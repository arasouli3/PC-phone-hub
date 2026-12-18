# Installation guide

This guide describes the current code snapshot. The PC service is Linux-oriented; the Android application is built separately.

## 1. Prepare the Linux PC

On Debian/Ubuntu, install the common system packages:

```bash
sudo apt update
sudo apt install -y \
  python3 python3-venv python3-dev build-essential libevdev-dev \
  adb ydotool playerctl pulseaudio-utils libnotify-bin
```

Package names vary by distribution. `pactl` is commonly provided by `pulseaudio-utils`, including on PipeWire desktops using PulseAudio compatibility.

Install and configure an NVIDIA driver that exposes NVML. The current daemon initializes `pynvml` and opens GPU index 0 during import; there is no CPU-only fallback in this snapshot.

Ensure the service user can access `/dev/uinput`. This may require loading the `uinput` kernel module and configuring a suitable group or udev rule. Avoid granting broad permanent permissions.

Configure `ydotool` and its daemon/permissions for your distribution and desktop session.

## 2. Install Python packages

From the repository root:

```bash
chmod +x pc-service/install.sh start.sh
./pc-service/install.sh
```

This creates `pc-service/.venv` and installs the runtime packages. The environment is generated locally and should not be committed.

## 3. Build and install Android

1. Install Android Studio and JDK 17.
2. Open the `android-app/` directory in Android Studio.
3. Allow Gradle sync. The project uses Android Gradle Plugin 8.2.2, Kotlin Gradle plugin 1.9.22, compile SDK 34, and min SDK 28.
4. Enable Developer options and USB debugging on the phone.
5. Connect the phone and accept the ADB authorization prompt.
6. Select the `app` run configuration and install it.

The app requests SMS, phone-state, contacts, calling, and answer-call permissions. Android restrictions vary by OS version, vendor, default dialer/role, and distribution policy. Grant only the permissions needed for the features being tested.

## 4. Start the PC service

From the repository root:

```bash
./start.sh
```

The launcher waits for an ADB device, sets up reverse port mapping for TCP 5577, and starts the Python daemon. Keep the terminal running, then open PC Hub on the phone.

Useful diagnostics:

```bash
adb devices
adb reverse --list
ss -ltn | grep 5577
```

The daemon should listen on `127.0.0.1:5577`, not `0.0.0.0`.

## 5. Run the desktop SMS client

In a second terminal:

```bash
pc-service/.venv/bin/python pc-service/sms_gui.py
```

The GUI reads the SQLite database populated by the daemon and phone synchronization.

## 6. Troubleshooting

- **Phone stays disconnected:** confirm `adb devices` shows `device`, not `unauthorized`; rerun the launcher and check `adb reverse --list`.
- **NVML initialization fails:** install/repair the NVIDIA driver and verify NVML is available. The current implementation assumes an NVIDIA GPU at index 0.
- **UInput creation fails:** check that the `uinput` module is loaded and the service user can access `/dev/uinput`.
- **Mouse movement fails:** verify `ydotool` works from the same user account and desktop session.
- **No media controls:** ensure the player exposes MPRIS and `playerctl -l` lists it.
- **No audio controls:** verify `pactl info` works and the PulseAudio/PipeWire Pulse service is running.
- **SMS does not send:** verify Android SMS permission, SIM selection, phone connectivity, and carrier service. Queue state is not a delivery receipt.

## Data location

SMS, contacts, and SIM information are stored in plaintext SQLite at `~/.local/share/phonepchub/sms.db`. Protect backups and delete them securely when no longer needed.
