# Architecture and protocol

## Components

### Android application (`android-app/`)

The landscape Kotlin app owns the dashboard, touchpad interactions, media/audio controls, socket connection, and data synchronization. Supporting classes implement the custom touchpad and volume slider, contacts access, SMS broadcasts, phone-state broadcasts, and call helper methods.

The app connects to `127.0.0.1:5577` from the phone's perspective. The ADB reverse mapping forwards this connection to the PC daemon.

### Linux service (`pc-service/sensor_daemon.py`)

The Python daemon:

- listens on `127.0.0.1:5577`;
- streams CPU, GPU, and memory telemetry;
- queries MPRIS players through `playerctl`;
- reads/changes audio sinks through `pactl`;
- injects mouse/scroll input using `ydotool` and `evdev.UInput`;
- exchanges SMS, contact, and SIM payloads with Android;
- retrieves public IP information from `api.ipify.org`.

The current implementation initializes NVML and creates a virtual input device at module import time. NVIDIA NVML and `/dev/uinput` availability are therefore startup prerequisites in this snapshot.

### Local store and desktop client

`sms_store.py` stores messages, pending outgoing messages, SIM records, and contacts in SQLite at:

```text
~/.local/share/phonepchub/sms.db
```

`sms_gui.py` is a PySide6 desktop client. It reads conversations and contacts from this database and queues outgoing SMS messages for the daemon to forward to the phone. Android sends those messages using its SMS APIs.

## Connection lifecycle

1. Connect the Android phone by USB and authorize the ADB host.
2. Run `start.sh`; it waits for an ADB device and configures `adb reverse tcp:5577 tcp:5577`.
3. The script starts `sensor_daemon.py`.
4. Launch PC Hub on the phone. It connects to its local `127.0.0.1:5577`.
5. The daemon accepts one active phone connection and manages reader/writer threads.
6. On connection, the daemon requests SMS history. The phone can synchronize SMS, contacts, and SIM metadata.

## Wire protocol

The transport is a persistent TCP stream with one UTF-8 JSON object per line. Both sides dispatch messages using the `type` property.

| Direction | Message types | Purpose |
|---|---|---|
| Phone → PC | `move`, `click`, `scroll` | Touchpad input |
| Phone → PC | `set_volume`, `set_output_device`, `media` | Audio and media control |
| Phone → PC | `sms_in`, `sms_history_batch`, `contacts_batch`, `sim_info` | Phone data synchronization |
| PC → Phone | `stats`, `network_info` | Telemetry and network status |
| PC → Phone | `now_playing_batch`, `audio_devices` | Media and audio state |
| PC → Phone | `request_sms_history`, `send_sms` | SMS synchronization and send request |
| PC → Phone | `call`, `answer_call` | Call helper actions |

There is no application-level authentication or encryption. The current trust boundary depends on loopback binding and ADB device authorization.

## Operational notes

- The daemon accepts one active client.
- `start.sh` expects `adb` on PATH and a locally installed PC service environment.
- The daemon and desktop SMS GUI share one SQLite database.
- The queue is marked sent when the daemon forwards a request to the phone; this is not confirmation of carrier delivery.
