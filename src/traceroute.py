"""Windows IPv4 traceroute using ICMP Echo probes and the IP Helper API."""

import argparse
import csv
import ctypes
import socket
import struct
import sys
from pathlib import Path


def traceroute(
    host: str,
    max_hops: int = 30,
    queries: int = 3,
    timeout: float = 2.0,
    csv_path: str | None = None,
    debug: bool = False,
) -> None:
    """Trace an IPv4 route on Windows by increasing ICMP Echo TTL values."""
    if sys.platform != "win32":
        print("traceroute: this project supports Windows only.", file=sys.stderr)
        raise SystemExit(1)

    try:
        destination_ip = socket.gethostbyname(host)
    except socket.gaierror as exc:
        print(f"traceroute: cannot resolve {host}: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    print(f"traceroute to {host} ({destination_ip}), {max_hops} hops max")
    _traceroute_windows(host, destination_ip, max_hops, queries, timeout, csv_path, debug)


def _traceroute_windows(
    host: str,
    destination_ip: str,
    max_hops: int,
    queries: int,
    timeout: float,
    csv_path: str | None,
    debug: bool,
) -> None:
    """Use Windows IP Helper to send ICMP Echo probes with a selected TTL."""

    class IPOptionInformation(ctypes.Structure):
        _fields_ = [
            ("ttl", ctypes.c_ubyte),
            ("tos", ctypes.c_ubyte),
            ("flags", ctypes.c_ubyte),
            ("options_size", ctypes.c_ubyte),
            ("options_data", ctypes.c_void_p),
        ]

    class IcmpEchoReply(ctypes.Structure):
        _fields_ = [
            ("address", ctypes.c_uint32),
            ("status", ctypes.c_uint32),
            ("round_trip_time", ctypes.c_uint32),
            ("data_size", ctypes.c_uint16),
            ("reserved", ctypes.c_uint16),
            ("data", ctypes.c_void_p),
            ("options", IPOptionInformation),
        ]

    ip_helper = ctypes.WinDLL("iphlpapi.dll", use_last_error=True)
    create_handle = ip_helper.IcmpCreateFile
    create_handle.argtypes = []
    create_handle.restype = ctypes.c_void_p
    close_handle = ip_helper.IcmpCloseHandle
    close_handle.argtypes = [ctypes.c_void_p]
    close_handle.restype = ctypes.c_int
    send_echo = ip_helper.IcmpSendEcho
    send_echo.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_uint16,
        ctypes.POINTER(IPOptionInformation),
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
    ]
    send_echo.restype = ctypes.c_uint32

    handle = create_handle()
    invalid_handle = ctypes.c_void_p(-1).value
    if handle in (None, invalid_handle):
        error = ctypes.get_last_error()
        print(f"traceroute: IcmpCreateFile failed (Windows error {error})", file=sys.stderr)
        raise SystemExit(1)

    destination = struct.unpack("=I", socket.inet_aton(destination_ip))[0]
    payload_bytes = b"icmp-tools traceroute"
    payload = ctypes.create_string_buffer(payload_bytes)
    rows: list[dict[str, str | int | float]] = []
    reached = False

    try:
        for hop in range(1, max_hops + 1):
            fields = [f"{hop:2}"]
            hop_address: str | None = None
            for probe in range(queries):
                options = IPOptionInformation(ttl=hop)
                reply_buffer = ctypes.create_string_buffer(1024)
                reply_count = send_echo(
                    handle,
                    destination,
                    ctypes.cast(payload, ctypes.c_void_p),
                    len(payload_bytes),
                    ctypes.byref(options),
                    ctypes.cast(reply_buffer, ctypes.c_void_p),
                    ctypes.sizeof(reply_buffer),
                    int(timeout * 1000),
                )

                if not reply_count:
                    if debug:
                        print(
                            f"debug: IcmpSendEcho timed out at ttl={hop}, "
                            f"probe={probe + 1}, Windows error={ctypes.get_last_error()}"
                        )
                    fields.append("*")
                    rows.append({"target": host, "destination_ip": destination_ip, "hop": hop,
                                 "probe": probe + 1, "address": "", "rtt_ms": "",
                                 "icmp_type": "", "icmp_code": "", "reached": 0})
                    continue

                reply = ctypes.cast(reply_buffer, ctypes.POINTER(IcmpEchoReply)).contents
                address = socket.inet_ntoa(struct.pack("=I", reply.address))
                status = int(reply.status)
                rtt_ms = float(reply.round_trip_time)
                if status == 11013:
                    message_type, message_code = 11, 0
                elif status == 11014:
                    message_type, message_code = 11, 1
                elif status == 0:
                    message_type, message_code = 0, 0
                else:
                    message_type, message_code = 3, max(0, min(status - 11002, 15))
                reached_target = status == 0 and address == destination_ip

                if debug:
                    print(
                        f"debug: IcmpSendEcho ttl={hop} probe={probe + 1} "
                        f"status={status} from={address} rtt={rtt_ms:.2f} ms"
                    )
                hop_address = hop_address or address
                fields.append(f"{rtt_ms:.2f} ms")
                rows.append({"target": host, "destination_ip": destination_ip, "hop": hop,
                             "probe": probe + 1, "address": address, "rtt_ms": f"{rtt_ms:.3f}",
                             "icmp_type": message_type, "icmp_code": message_code,
                             "reached": int(reached_target)})
                if reached_target:
                    reached = True

            print(f"{' '.join(fields[:1])}  {hop_address or '*'}  {'  '.join(fields[1:])}")
            if reached:
                break
    finally:
        close_handle(handle)

    if csv_path:
        output = Path(csv_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        columns = ("target", "destination_ip", "hop", "probe", "address", "rtt_ms",
                   "icmp_type", "icmp_code", "reached")
        with output.open("w", newline="", encoding="utf-8") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)
        print(f"Probe data written to {output}")
    if not reached:
        print(f"Maximum hop count ({max_hops}) reached without an Echo Reply from the target.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Trace an IPv4 route on Windows with ICMP Echo probes."
    )
    parser.add_argument("host", help="Target hostname or IPv4 address")
    parser.add_argument("-m", "--max-hops", type=int, default=30, help="Maximum TTL (default: 30)")
    parser.add_argument("-q", "--queries", type=int, default=3, help="Probes per hop (default: 3)")
    parser.add_argument("-w", "--timeout", type=float, default=2.0, help="Timeout per probe in seconds")
    parser.add_argument("--csv", help="Write per-probe results to this CSV path")
    parser.add_argument("--debug", action="store_true", help="Print Windows ICMP status details")
    args = parser.parse_args()
    if args.max_hops < 1 or args.queries < 1 or args.timeout <= 0:
        parser.error("max-hops and queries must be positive, and timeout must be greater than zero")
    traceroute(args.host, args.max_hops, args.queries, args.timeout, args.csv, args.debug)


if __name__ == "__main__":
    main()
