# Current functionality and limitations

This page reflects behavior present in the supplied source files, not a roadmap or a claim that every feature has been tested on every device.

## Implemented in the source

| Area | Current behavior |
|---|---|
| PC telemetry | CPU utilization and package temperature (when exposed by `psutil`), NVIDIA GPU utilization/temperature, RAM utilization |
| Network status | PC local IP and public IP; public IP lookup uses `https://api.ipify.org` |
| Touchpad | Relative pointer movement, tap/left click, two-finger tap/right click, two-finger scroll |
| Media | Enumerates `playerctl` players, reads title/artist/play state/artwork, play/pause, next, previous |
| Audio | Reads/sets default sink volume, lists audio output devices, switches default sink and moves current sink inputs |
| SMS | Receives SMS events, requests and imports SMS history, queues desktop-composed SMS for phone-side sending |
| Contacts | Imports phone contacts and resolves sender names for desktop notifications |
| SIM metadata | Imports subscription ID, slot, display name, and carrier name |
| Desktop client | PySide6 conversations and contacts view, outgoing SMS queue, light/dark/automatic theme |
| Calls | Incoming-call notifications and Android-side helper functions for call placement/answering |

## Known gaps and constraints

- **No test suite is included** in the supplied snapshot. This documentation pass does not establish hardware-level correctness.
- **NVIDIA-only telemetry assumption:** `pynvml` is initialized unconditionally and GPU index 0 is opened at module load. Systems without a supported NVIDIA GPU will fail to start the service until the code is changed.
- **Drag is incomplete:** the Android app emits `mouse_down`/`mouse_up`, but the PC handler currently logs these commands as no-ops. Drag-to-select is therefore not implemented end-to-end.
- **USB/ADB transport only:** the launcher configures ADB reverse on port 5577. There is no Wi-Fi discovery/pairing flow, TLS, or Internet relay.
- **Single client:** the daemon accepts one phone connection at a time.
- **No protocol authentication:** the service binds to loopback and relies on ADB authorization as its trust boundary.
- **SMS delivery state is optimistic:** the PC queue is marked sent after the daemon forwards the request to the phone; this is not a carrier delivery receipt.
- **Android compatibility needs review:** the app targets API 28. Newer Android releases may impose additional restrictions on SMS, contacts, phone state, and call-related operations.
- **Call workflow is device/role dependent:** call permissions and APIs can be restricted by Android version and device policy; validate on the intended phone.
- **Data is stored unencrypted:** the local SQLite database contains SMS, contact, and SIM information.
- **Desktop integration is Linux-specific:** the daemon depends on `ydotool`, `/dev/uinput`, `playerctl`, `pactl`, and Linux desktop services.

## Permissions and privacy

The Android manifest declares Internet, SMS, phone-state, contacts, call, and answer-call permissions. The app should be treated as handling sensitive personal communications data. Only install it on a phone you control, grant permissions intentionally, and protect the Linux account and database backups.
