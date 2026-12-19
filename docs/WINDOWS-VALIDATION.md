# Windows validation checklist

- [ ] adb devices lists the authorized phone and adb reverse --list includes tcp:5577.
- [ ] Service binds only to 127.0.0.1:5577.
- [ ] Android app connects and CPU/RAM/network telemetry updates.
- [ ] Touchpad movement, left/right click, scroll, and drag work.
- [ ] Media controls and metadata/artwork work with supported Windows media apps.
- [ ] Volume control works and endpoint enumeration reflects connected devices.
- [ ] NVIDIA telemetry works with supported driver/nvidia-smi; systems without it do not crash.
- [ ] Disconnect/reconnect phone and confirm a new session is accepted.
- [ ] Confirm no listener is exposed on LAN interfaces.

Do not consider the Windows backend production-ready until this checklist is run on supported Windows versions.
