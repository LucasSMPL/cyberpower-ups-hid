import hid
import time

CYBERPOWER_VENDOR_ID = 0x0764
STATUS_ONLINE = 0x11
STATUS_ON_BATTERY = 0x04
KNOWN_STATUSES = {STATUS_ONLINE, STATUS_ON_BATTERY}

STATUS_LABELS = {
    STATUS_ONLINE: "ONLINE",
    STATUS_ON_BATTERY: "ON BATTERY",
}


def find_ups():
    matches = [d for d in hid.enumerate() if d["vendor_id"] == CYBERPOWER_VENDOR_ID]
    if not matches:
        print("No CyberPower HID Device Found.")
        return None

    d = matches[0]
    print(
        f"Found: {d.get('product_string')!r}  "
        f"VID={d['vendor_id']:#06x} PID={d['product_id']:#06x}"
    )
    return d


def decode_report_08(data):
    charge = data[1]
    runtime_s = int.from_bytes(data[2:4], "little")
    runtime_low_s = int.from_bytes(data[4:6], "little")
    return (
        f"battery={charge}%  "
        f"runtime={runtime_s}s ({runtime_s / 60:.1f} min)  "
        f"runtime_low_threshold={runtime_low_s}s"
    )


def describe_status(status_byte):
    if status_byte in STATUS_LABELS:
        return STATUS_LABELS[status_byte]
    return f"transitional ({status_byte:#04x} / {status_byte:08b}b)"


def decode_report_0b(data):
    status_byte = data[1]
    return f"status={describe_status(status_byte)}  (raw={status_byte:#04x} / {status_byte:08b}b)"


def decode_report_19(data):
    watts = int.from_bytes(data[1:3], "little")
    return f"realpower={watts}W"


def decode_report_1d(data):
    va = int.from_bytes(data[1:3], "little")
    return f"apparent_power={va}VA"


def main():
    info = find_ups()
    if not info:
        return

    h = hid.device()
    try:
        h.open_path(info["path"])
    except OSError as e:
        print(f"Couldn't Open Device: {e}")
        print("Check System Settings > Privacy & Security > Input Monitoring.")
        return

    h.set_nonblocking(True)
    print("\nOpened device. Reading input reports (Ctrl+C to stop).\n")

    last_confirmed_status = None

    try:
        while True:
            data = h.read(64)
            if data:
                ts = time.strftime("%H:%M:%S")
                report_id = data[0]

                if report_id == 0x08:
                    print(f"[{ts}] [0x08] {decode_report_08(data)}")

                elif report_id == 0x0b:
                    status_byte = data[1]
                    print(f"[{ts}] [0x0b] {decode_report_0b(data)}")

                    if status_byte in KNOWN_STATUSES:
                        if (
                            last_confirmed_status is not None
                            and status_byte != last_confirmed_status
                        ):
                            old_label = STATUS_LABELS[last_confirmed_status]
                            new_label = STATUS_LABELS[status_byte]
                            print(f"          *** STATUS CHANGE: {old_label} -> {new_label} ***")
                        last_confirmed_status = status_byte

                elif report_id == 0x19:
                    print(f"[{ts}] [0x19] {decode_report_19(data)}")

                elif report_id == 0x1d:
                    print(f"[{ts}] [0x1d] {decode_report_1d(data)}")

                else:
                    print(f"[{ts}] [{report_id:#04x}] raw: {bytes(data).hex(' ')}")

            time.sleep(0.2)
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        h.close()


if __name__ == "__main__":
    main()
