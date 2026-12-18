# Current functionality and limitations

This page reflects behavior present in the supplied source, not a roadmap or a claim that every feature has been validated on every device.

## Implemented in source

| Area | Current behavior |
|---|---|
| PC telemetry | CPU utilization and package temperature where exposed, NVIDIA GPU utilization/temperature, RAM utilization |
| Network status | PC local and public IP; public IP lookup uses `https://api.ipify.org` |
| Touchpad | Relative pointer movement, tap/left click, two-finger tap/right click, two-finger scroll |
| Media | MPRIS player enumeration/metadata/artwork, play/pause, next, previous |
| Audio | Default sink volume, output-device listing/switching, moving current sink inputs |
| SMS | Incoming SMS events, history import, desktop-originated SMS requests forwarded to phone |
| Contacts | Phone contacts import and sender-name resolution |
| SIM metadata | Subscription ID, slot, display name, carrier name |
| Desktop client | PySide6 conversations/contacts view, outgoing queue, light/dark/automatic theme |
| Calls | Incoming-call notifications and Android-side helper functions |

## Known gaps and constraints

- No automated test suite is included in the supplied snapshot.
- NVIDIA NVML is initialized unconditionally and GPU index 0 is opened at module load. Systems without a supported NVIDIA GPU may fail to start the daemon.
- Dragging is incomplete: Android emits mouse down/up events, but the PC handler currently treats them as no-ops.
- USB/ADB transport only; no Wi-Fi pairing, TLS, or Internet relay.
- One active phone connection at a time.
- No application-level protocol authentication or encryption.
- SMS queue state is optimistic and is not a carrier delivery receipt.
- Android API/permission compatibility should be reviewed for newer releases.
- Call workflows depend on Android version, permissions, device policy, and default dialer/role.
- SMS, contacts, and SIM data are stored unencrypted in SQLite.
- Desktop integration is Linux-specific and depends on `ydotool`, `/dev/uinput`, `playerctl`, `pactl`, and desktop services.

## Permissions and privacy

The Android manifest declares Internet, SMS, phone-state, contacts, call, and answer-call permissions. Treat this application as handling sensitive personal communications data. Install it only on a phone you control, grant permissions intentionally, and protect the Linux account and database backups.
