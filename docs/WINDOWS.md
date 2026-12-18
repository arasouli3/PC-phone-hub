# Windows PC backend

The Windows service shares the Android app protocol and listens only on 127.0.0.1:5577. Connect and authorize the phone with USB debugging, then run start-windows.ps1.

## Implemented in this initial backend

- CPU and RAM utilization; CPU temperature is reported unavailable because Windows has no portable package-temperature API.
- NVIDIA GPU utilization/temperature when nvidia-smi is installed; zero values otherwise.
- Win32 mouse movement, left/right click, held-button drag, and vertical scrolling.
- Global play/pause, next, and previous media keys.
- Windows media-session metadata and thumbnail artwork through WinRT GSMTC (requires a supported Windows version and compatible winsdk package).
- Default output volume through pycaw/Core Audio.
- Audio endpoint enumeration and local/public IP reporting.

## Known gaps

- SMS, contacts, SIM synchronization, calls, and phone notifications are delegated to Windows Phone Link.
- Default audio-output switching is not implemented yet; selecting a device currently logs that limitation rather than falsely reporting success.
- GPU telemetry is currently NVIDIA-only. AMD/Intel telemetry is a follow-up.
- WinRT session/artwork behavior, input injection, pycaw, and ADB require validation on an actual Windows desktop.

## Install

In PowerShell at the repository root:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\pc-service\install-windows.ps1
.\start-windows.ps1
```

Install Android Platform Tools, enable USB debugging, authorize the PC, and verify adb devices reports the phone as device. The service must remain loopback-only; do not expose port 5577 to a network.
