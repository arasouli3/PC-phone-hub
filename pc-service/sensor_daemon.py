import base64
import io
import json
import queue
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import psutil
import pynvml
import sms_store
import urllib.request
from evdev import UInput, ecodes as uinput_ecodes
from PIL import Image

HOST = "127.0.0.1"
PORT = 5577
STATS_INTERVAL = 1.0
MEDIA_INTERVAL = 2.0
DEVICES_INTERVAL = 5.0

pynvml.nvmlInit()
gpu_handle = pynvml.nvmlDeviceGetHandleByIndex(0)

scroll_device = UInput(
    {uinput_ecodes.EV_REL: [uinput_ecodes.REL_WHEEL, uinput_ecodes.REL_HWHEEL]},
    name="phone-pc-hub-scroll",
)
scroll_accum_y = 0.0
SCROLL_PIXELS_PER_NOTCH = 15.0

outbound_queue = queue.Queue()
last_art_url_by_player = {}


def get_cpu_stats():
    temps = psutil.sensors_temperatures().get("coretemp", [])
    package_temp = None
    for entry in temps:
        if entry.label.lower().startswith("package"):
            package_temp = entry.current
    return {"usage_percent": psutil.cpu_percent(interval=None), "package_temp_c": package_temp}


def get_gpu_stats():
    util = pynvml.nvmlDeviceGetUtilizationRates(gpu_handle)
    temp = pynvml.nvmlDeviceGetTemperature(gpu_handle, pynvml.NVML_TEMPERATURE_GPU)
    return {"usage_percent": util.gpu, "temp_c": temp}


def run_ydotool(args):
    try:
        subprocess.run(["ydotool"] + args, check=False, timeout=2)
    except Exception as e:
        print(f"ydotool error: {e}")


def notify(title, body):
    try:
        subprocess.run(["notify-send", title, body], check=False, timeout=2)
    except Exception as e:
        print(f"notify-send error: {e}")


def handle_scroll(dy):
    global scroll_accum_y
    scroll_accum_y += (-dy) / SCROLL_PIXELS_PER_NOTCH
    notches = int(scroll_accum_y)
    if notches != 0:
        step = 1 if notches > 0 else -1
        for _ in range(abs(notches)):
            scroll_device.write(uinput_ecodes.EV_REL, uinput_ecodes.REL_WHEEL, step)
            scroll_device.syn()
        scroll_accum_y -= notches


def get_volume_percent():
    try:
        out = subprocess.run(
            ["pactl", "get-sink-volume", "@DEFAULT_SINK@"],
            capture_output=True, text=True, timeout=2,
        )
        m = re.search(r"(\d+)%", out.stdout)
        if m:
            return int(m.group(1))
    except Exception as e:
        print(f"volume read error: {e}")
    return None


def set_volume_percent(pct):
    pct = max(0, min(100, int(pct)))
    try:
        subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{pct}%"], check=False, timeout=2)
    except Exception as e:
        print(f"volume set error: {e}")


def list_players():
    try:
        out = subprocess.run(["playerctl", "-l"], capture_output=True, text=True, timeout=2)
        if out.returncode != 0:
            return []
        return [p.strip() for p in out.stdout.splitlines() if p.strip()]
    except Exception as e:
        print(f"playerctl -l error: {e}")
        return []


def get_player_metadata(player):
    try:
        out = subprocess.run(
            ["playerctl", "-p", player, "metadata", "--format",
             "{{title}}\t{{artist}}\t{{status}}\t{{mpris:artUrl}}"],
            capture_output=True, text=True, timeout=2,
        )
        if out.returncode != 0 or not out.stdout.strip():
            return None
        parts = out.stdout.strip("\n").split("\t")
        while len(parts) < 4:
            parts.append("")
        title, artist, status, art_url = parts[0], parts[1], parts[2], parts[3]
        return {"title": title, "artist": artist, "playing": status.strip().lower() == "playing", "art_url": art_url}
    except Exception as e:
        print(f"playerctl metadata error ({player}): {e}")
        return None


def fetch_artwork_b64(url):
    try:
        if url.startswith("file://"):
            path = url[7:]
            with open(path, "rb") as f:
                raw = f.read()
        elif url.startswith("http"):
            with urllib.request.urlopen(url, timeout=3) as resp:
                raw = resp.read()
        else:
            return None
        img = Image.open(io.BytesIO(raw)).convert("RGB")
        img.thumbnail((240, 240))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=80)
        return base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception as e:
        print(f"artwork fetch error: {e}")
        return None


def build_media_batch_payload():
    players = list_players()
    entries = []
    seen = set()
    for player in players:
        info = get_player_metadata(player)
        if info is None:
            continue
        seen.add(player)
        art_url = info["art_url"]
        prev_url = last_art_url_by_player.get(player)
        art_changed = art_url != prev_url
        art_b64 = None
        if art_changed:
            last_art_url_by_player[player] = art_url
            if art_url:
                art_b64 = fetch_artwork_b64(art_url)
        entries.append({
            "player_id": player,
            "title": info["title"],
            "artist": info["artist"],
            "playing": info["playing"],
            "art_changed": art_changed,
            "art_b64": art_b64,
        })
    for stale in list(last_art_url_by_player.keys()):
        if stale not in seen:
            del last_art_url_by_player[stale]

    return {
        "type": "now_playing_batch",
        "players": entries,
        "volume_percent": get_volume_percent(),
    }


def list_audio_sinks():
    try:
        out = subprocess.run(["pactl", "-f", "json", "list", "sinks"], capture_output=True, text=True, timeout=2)
        default_out = subprocess.run(["pactl", "get-default-sink"], capture_output=True, text=True, timeout=2)
        default_name = default_out.stdout.strip()
        sinks = json.loads(out.stdout)
        devices = []
        for sink in sinks:
            name = sink.get("name", "")
            description = sink.get("description", name)
            devices.append({"name": name, "description": description, "is_default": name == default_name})
        return devices
    except Exception as e:
        print(f"list_audio_sinks error: {e}")
        return []


def set_output_device(name):
    try:
        subprocess.run(["pactl", "set-default-sink", name], check=False, timeout=2)
        moved = subprocess.run(
            ["pactl", "-f", "json", "list", "sink-inputs"], capture_output=True, text=True, timeout=2
        )
        inputs = json.loads(moved.stdout)
        for item in inputs:
            idx = item.get("index")
            if idx is not None:
                subprocess.run(["pactl", "move-sink-input", str(idx), name], check=False, timeout=2)
    except Exception as e:
        print(f"set_output_device error: {e}")


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
        finally:
            s.close()
    except Exception:
        return "unknown"


_global_ip_cache = {"value": "unknown", "last_checked": 0.0}


def get_global_ip():
    now = time.time()
    if now - _global_ip_cache["last_checked"] < 30:
        return _global_ip_cache["value"]
    try:
        with urllib.request.urlopen("https://api.ipify.org", timeout=3) as resp:
            ip = resp.read().decode().strip()
            _global_ip_cache["value"] = ip
    except Exception as e:
        print(f"global ip fetch error: {e}")
    _global_ip_cache["last_checked"] = now
    return _global_ip_cache["value"]


def handle_contacts_batch(contacts):
    for c in contacts:
        name = c.get("name", "")
        phone = c.get("phone", "")
        if phone:
            sms_store.upsert_contact(name or phone, phone)


def handle_sms_history_batch(messages):
    for m in messages:
        direction = "in" if m.get("msg_type") == 1 else "out"
        sub_id = m.get("subscription_id")
        if sub_id is False or sub_id is None:
            sub_id = None
        sms_store.insert_message(
            address=m.get("address", ""),
            body=m.get("body", ""),
            direction=direction,
            ts=m.get("date"),
            subscription_id=sub_id,
        )


def handle_sim_info(sims):
    for s in sims:
        sms_store.upsert_sim(
            subscription_id=s.get("subscription_id"),
            slot_index=s.get("slot_index"),
            display_name=s.get("display_name", ""),
            carrier_name=s.get("carrier_name", ""),
        )


def pending_send_poller():
    while True:
        for row_id, address, body, subscription_id in sms_store.get_unsent():
            payload = {"type": "send_sms", "to": address, "body": body}
            if subscription_id is not None:
                payload["subscription_id"] = subscription_id
            outbound_queue.put(json.dumps(payload))
            sms_store.mark_sent(row_id)
            sms_store.insert_message(address, body, "out", subscription_id=subscription_id)
        time.sleep(1.0)


def handle_command_from_phone(cmd):
    cmd_type = cmd.get("type")
    if cmd_type == "move":
        dx = int(cmd.get("dx", 0))
        dy = int(cmd.get("dy", 0))
        if dx or dy:
            run_ydotool(["mousemove", "-x", str(dx), "-y", str(dy)])
    elif cmd_type == "click":
        button = cmd.get("button", "left")
        code = "0xC0" if button == "left" else "0xC1"
        run_ydotool(["click", code])
    elif cmd_type == "media":
        action = cmd.get("action")
        player = cmd.get("player")
        base = ["playerctl"]
        if player:
            base += ["-p", player]
        if action == "play_pause":
            base.append("play-pause")
        elif action == "next":
            base.append("next")
        elif action == "prev":
            base.append("previous")
        else:
            return
        try:
            subprocess.run(base, check=False, timeout=2)
        except Exception as e:
            print(f"playerctl control error: {e}")
    elif cmd_type == "scroll":
        handle_scroll(int(cmd.get("dy", 0)))
    elif cmd_type == "mouse_down":
        print("mouse_down received - waiting on ydotool click syntax confirmation, no-op for now")
    elif cmd_type == "mouse_up":
        print("mouse_up received - waiting on ydotool click syntax confirmation, no-op for now")
    elif cmd_type == "set_volume":
        set_volume_percent(int(cmd.get("percent", 50)))
    elif cmd_type == "set_output_device":
        name = cmd.get("name")
        if name:
            set_output_device(name)
    elif cmd_type == "sms_in":
        sender = cmd.get("from", "unknown")
        body = cmd.get("body", "")
        sub_id = cmd.get("subscription_id")
        ts = cmd.get("ts")
        print(f"[SMS] from {sender}: {body}")
        notify(f"SMS from {sender}", body)
        sms_store.insert_message(sender, body, "in", ts=ts, subscription_id=sub_id)
    elif cmd_type == "sms_history_batch":
        handle_sms_history_batch(cmd.get("messages", []))
    elif cmd_type == "contacts_batch":
        handle_contacts_batch(cmd.get("contacts", []))
    elif cmd_type == "incoming_call":
        number = cmd.get("number", "unknown")
        name = sms_store.get_contact_name(number) or number
        print(f"[CALL] incoming from {name}")
        notify("Incoming call", name)
    elif cmd_type == "sim_info":
        handle_sim_info(cmd.get("sims", []))


def writer_loop(conn, stop_event):
    last_stats_time = 0.0
    last_media_time = 0.0
    last_devices_time = 0.0
    while not stop_event.is_set():
        try:
            pending = outbound_queue.get_nowait()
            conn.sendall((pending + "\n").encode("utf-8"))
        except queue.Empty:
            pass
        except (BrokenPipeError, ConnectionResetError, OSError):
            stop_event.set()
            break

        now = time.time()
        if now - last_stats_time >= STATS_INTERVAL:
            payload = {
                "type": "stats",
                "cpu": get_cpu_stats(),
                "gpu": get_gpu_stats(),
                "ram_percent": psutil.virtual_memory().percent,
                "ts": now,
            }
            try:
                conn.sendall((json.dumps(payload) + "\n").encode("utf-8"))
            except (BrokenPipeError, ConnectionResetError, OSError):
                stop_event.set()
                break
            last_stats_time = now

        if now - last_media_time >= MEDIA_INTERVAL:
            payload = build_media_batch_payload()
            try:
                conn.sendall((json.dumps(payload) + "\n").encode("utf-8"))
            except (BrokenPipeError, ConnectionResetError, OSError):
                stop_event.set()
                break
            last_media_time = now

        if now - last_devices_time >= DEVICES_INTERVAL:
            payload = {"type": "audio_devices", "devices": list_audio_sinks()}
            try:
                conn.sendall((json.dumps(payload) + "\n").encode("utf-8"))
            except (BrokenPipeError, ConnectionResetError, OSError):
                stop_event.set()
                break
            network_payload = {
                "type": "network_info",
                "local_ip": get_local_ip(),
                "global_ip": get_global_ip(),
            }
            try:
                conn.sendall((json.dumps(network_payload) + "\n").encode("utf-8"))
            except (BrokenPipeError, ConnectionResetError, OSError):
                stop_event.set()
                break
            last_devices_time = now

        time.sleep(0.05)


def reader_loop(conn, stop_event):
    buf = b""
    while not stop_event.is_set():
        try:
            data = conn.recv(4096)
        except OSError:
            stop_event.set()
            break
        if not data:
            stop_event.set()
            break
        buf += data
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            if not line.strip():
                continue
            try:
                cmd = json.loads(line.decode("utf-8"))
                handle_command_from_phone(cmd)
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass


def stdin_loop():
    print("Type: sms <number> <message text>   (then Enter) to send a text.")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        parts = line.split(" ", 2)
        if len(parts) == 3 and parts[0] == "sms":
            _, number, body = parts
            payload = {"type": "send_sms", "to": number, "body": body}
            outbound_queue.put(json.dumps(payload))
            print(f"Queued SMS to {number}")
        else:
            print("Usage: sms <number> <message>")


def handle_client(conn):
    with conn:
        stop_event = threading.Event()
        t_writer = threading.Thread(target=writer_loop, args=(conn, stop_event), daemon=True)
        t_reader = threading.Thread(target=reader_loop, args=(conn, stop_event), daemon=True)
        t_writer.start()
        t_reader.start()
        t_writer.join()
        t_reader.join()


def main():
    sms_store.init_db()
    threading.Thread(target=stdin_loop, daemon=True).start()
    threading.Thread(target=pending_send_poller, daemon=True).start()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((HOST, PORT))
        server.listen(1)
        print(f"Listening on {HOST}:{PORT}")
        while True:
            conn, _ = server.accept()
            print("Phone connected")
            outbound_queue.put(json.dumps({"type": "request_sms_history"}))
            handle_client(conn)
            print("Phone disconnected")


if __name__ == "__main__":
    main()
