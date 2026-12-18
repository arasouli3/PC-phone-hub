# Architecture and protocol

## Components

### Android application (`android-app/`)

The Android app is a landscape Kotlin activity. `MainActivity` owns the dashboard pages, touchpad callbacks, media controls, volume controls, socket connection, and data synchronization. Supporting classes provide the custom touchpad and volume slider, contacts access, SMS broadcasts, phone-state broadcasts, and call helper methods.

The app connects to `127.0.0.1:5577` from the phone's point of view. That address is made to reach the PC daemon by the ADB reverse rule configured by `start.sh`.

### Linux PC service (`pc-service/sensor_daemon.py`)

The Python daemon:

- opens a TCP listener on `127.0.0.1:5577`;
- streams CPU, GPU, and memory telemetry;
- queries media players using MPRIS through `playerctl`;
- reads/changes audio sinks using `pactl`;
- injects mouse and scroll input using `ydotool` and `evdev`'s `UInput`;
- exchanges SMS, contact, and SIM payloads with the Android app;
- retrieves the public IP using `api.ipify.org`.

The implementation currently initializes `pynvml` and creates a virtual input device at module import time. That means GPU/NVML and `/dev/uinput` availability are prerequisites for starting the daemon as it stands.

### Local data and desktop client

`sms_store.py` stores messages, pending outgoing messages, SIM records, and contacts in SQLite at:

```text
~/.local/share/phonepchub/sms.db
```

`sms_gui.py` is a PySide6 desktop application that reads this database, shows conversations and contacts, and queues outgoing SMS messages. The daemon polls the pending-send table and forwards messages to the phone, which sends them using Android's `SmsManager`.

## Connection lifecycle

1. Connect the Android phone to the Linux PC over USB and authorize the ADB host.
2. Run `start.sh`; it waits for an ADB device and executes `adb reverse tcp:5577 tcp:5577`.
3. The script starts `sensor_daemon.py`.
4. Launch PC Hub on the phone. The app repeatedly attempts to connect to its local `127.0.0.1:5577`.
5. The daemon accepts one phone connection at a time and runs separate reader/writer threads for the session.
6. On connection, the daemon requests SMS history. The phone sends history, contacts, and SIM metadata in batches when requested or synchronized from the app UI.

## Wire protocol

The transport is a persistent TCP stream carrying one JSON object per line (UTF-8, newline-delimited JSON). Both sides read complete lines and dispatch on the `type` property.

Representative message types include:

| Direction | Type | Purpose |
|---|---|---|
| Phone → PC | `move`, `click`, `scroll` | Touchpad input |
| Phone → PC | `set_volume`, `set_output_device`, `media` | Desktop audio/media control |
| Phone → PC | `sms_in`, `sms_history_batch`, `contacts_batch`, `sim_info` | Phone data synchronization |
| PC → Phone | `stats`, `network_info` | System/network telemetry |
| PC → Phone | `now_playing_batch`, `audio_devices` | Media and audio state |
| PC → Phone | `request_sms_history`, `send_sms` | SMS synchronization and send request |
| PC → Phone | `call`, `answer_call` | Call helper actions |

The protocol has no authentication or encryption layer. Its current trust boundary relies on the service binding to loopback and ADB's USB debugging authorization. Keep the listener on loopback.

## Operational notes

- The daemon accepts a single active client; it is not a multi-phone server.
- `start.sh` expects `adb` on `PATH` and a pre-installed `pc-service/.venv`.
- `install.sh` creates that local environment; generated environments are intentionally excluded from version control.
- The SMS GUI and daemon share the same SQLite database.
- The daemon marks queued SMS rows as sent when it enqueues them for delivery to the phone; this is not an end-to-end carrier delivery receipt.
