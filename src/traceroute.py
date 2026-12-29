"""A small IPv4 UDP traceroute implementation using raw ICMP reception."""

import argparse
import csv
import select
import socket
import sys
import time
from pathlib import Path

from icmp_utils import parse_icmp, parse_ip_header


def receive_probe(
    recv_sock: socket.socket, source_port: int, destination_port: int,
    sent_at: float, timeout: float
) -> tuple[str, float, int, int] | None:
    """Wait for an ICMP error that quotes the UDP probe's destination port."""
    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return None
        ready, _, _ = select.select([recv_sock], [], [], remaining)
        if not ready:
            return None
        packet, address = recv_sock.recvfrom(65535)
        try:
            ip_header = parse_ip_header(packet)
            message = parse_icmp(packet)
        except ValueError:
            continue
        if (
            ip_header.protocol == socket.IPPROTO_ICMP
            and message.type in (3, 11)
            and message.embedded_ip is not None
            and message.embedded_ip.protocol == socket.IPPROTO_UDP
            and message.embedded_source_port == source_port
            and message.embedded_destination_port == destination_port
        ):
            return address[0], (time.monotonic() - sent_at) * 1000, message.type, message.code


def traceroute(
    host: str,
    max_hops: int = 30,
    queries: int = 3,
    timeout: float = 2.0,
    csv_path: str | None = None,
) -> None:
    """Trace an IPv4 route with UDP probes and ICMP error replies."""
    try:
        destination_ip = socket.gethostbyname(host)
    except socket.gaierror as exc:
        print(f"traceroute: cannot resolve {host}: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    print(f"traceroute to {host} ({destination_ip}), {max_hops} hops max")
    rows: list[dict[str, str | int | float]] = []
    reached = False
    try:
        recv_sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP)
        send_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    except PermissionError:
        print("Error: raw ICMP socket requires root/administrator privileges.", file=sys.stderr)
        raise SystemExit(1)

    with recv_sock, send_sock:
        for hop in range(1, max_hops + 1):
            fields = [f"{hop:2}"]
            hop_address: str | None = None
            for probe in range(queries):
                destination_port = 33434 + (hop - 1) * queries + probe
                send_sock.setsockopt(socket.SOL_IP, socket.IP_TTL, hop)
                start = time.monotonic()
                try:
                    send_sock.sendto(b"icmp-tools traceroute", (destination_ip, destination_port))
                    reply = receive_probe(
                        recv_sock, send_sock.getsockname()[1], destination_port, start, timeout
                    )
                except OSError as exc:
                    print(f"Network error: {exc}", file=sys.stderr)
                    reply = None

                if reply is None:
                    fields.append("*")
                    rows.append({"target": host, "destination_ip": destination_ip, "hop": hop,
                                 "probe": probe + 1, "address": "", "rtt_ms": "",
                                 "icmp_type": "", "icmp_code": "", "reached": 0})
                    continue

                address, rtt_ms, message_type, message_code = reply
                hop_address = hop_address or address
                fields.append(f"{rtt_ms:.2f} ms")
                rows.append({"target": host, "destination_ip": destination_ip, "hop": hop,
                             "probe": probe + 1, "address": address, "rtt_ms": f"{rtt_ms:.3f}",
                             "icmp_type": message_type, "icmp_code": message_code,
                             "reached": int(message_type == 3 and message_code == 3)})
                if message_type == 3 and message_code == 3 and address == destination_ip:
                    reached = True
            print(f"{' '.join(fields[:1])}  {hop_address or '*'}  {'  '.join(fields[1:])}")
            if reached:
                break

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
        print(f"Maximum hop count ({max_hops}) reached without a Port Unreachable from the target.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Trace an IPv4 route with UDP probes.")
    parser.add_argument("host", help="Target hostname or IPv4 address")
    parser.add_argument("-m", "--max-hops", type=int, default=30, help="Maximum TTL (default: 30)")
    parser.add_argument("-q", "--queries", type=int, default=3, help="Probes per hop (default: 3)")
    parser.add_argument("-w", "--timeout", type=float, default=2.0, help="Timeout per probe in seconds")
    parser.add_argument("--csv", help="Write per-probe results to this CSV path")
    args = parser.parse_args()
    if args.max_hops < 1 or args.queries < 1 or args.timeout <= 0:
        parser.error("max-hops and queries must be positive, and timeout must be greater than zero")
    traceroute(args.host, args.max_hops, args.queries, args.timeout, args.csv)


if __name__ == "__main__":
    main()
