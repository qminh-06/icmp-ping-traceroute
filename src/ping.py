import argparse
import ctypes
import os
import select
import socket
import struct
import sys
import time

from icmp_utils import build_echo_request, parse_icmp, parse_ip_header


def send_one_ping(sock: socket.socket, dest_ip: str, identifier: int, seq: int) -> float:
    """Tạo gói Echo Request kèm timestamp trong payload và gửi đi."""
    payload = struct.pack("!d", time.monotonic())
    packet = build_echo_request(identifier, seq, payload)
    send_time = time.monotonic()
    sock.sendto(packet, (dest_ip, 0))
    return send_time


def receive_one_ping(
    sock: socket.socket, identifier: int, seq: int, timeout: float
) -> tuple[float, int, str] | None:
    """Đợi và kiểm tra Echo Reply khớp identifier & sequence.
    Trả về (rtt_ms, ttl, source_ip) hoặc None nếu timeout.
    """
    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return None

        ready = select.select([sock], [], [], remaining)
        if not ready[0]:
            return None

        packet, addr = sock.recvfrom(1024)
        recv_time = time.monotonic()
        source_ip = addr[0]

        try:
            ip_header = parse_ip_header(packet)
            icmp_msg = parse_icmp(packet)
        except ValueError:
            continue

        # Chỉ nhận Echo Reply (type=0, code=0) khớp đúng id và sequence của mình
        if (
            icmp_msg.type == 0
            and icmp_msg.code == 0
            and icmp_msg.identifier == identifier
            and icmp_msg.sequence == seq
        ):
            # Lấy thời gian gửi từ payload (nằm sau IP header + 8 byte ICMP header)
            payload_offset = ip_header.header_length + 8
            if len(packet) >= payload_offset + 8:
                send_time = struct.unpack("!d", packet[payload_offset : payload_offset + 8])[0]
            else:
                # Fallback nếu payload bị thiếu
                return None

            rtt_ms = (recv_time - send_time) * 1000.0
            return rtt_ms, ip_header.ttl, source_ip


def ping(host: str, count: int = 4, timeout: float = 1.0) -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.winmm.timeBeginPeriod(1)
        except OSError:
            pass
    try:
        dest_ip = socket.gethostbyname(host)
    except socket.gaierror as e:
        print(f"ping: cannot resolve {host}: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"PING {host} ({dest_ip}): 8 data bytes")

    identifier = os.getpid() & 0xFFFF
    rtts: list[float] = []
    received = 0

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP)
    except PermissionError:
        print(
            "Error: raw sockets require an elevated Administrator shell on Windows.",
            file=sys.stderr,
        )
        sys.exit(1)

    with sock:
        for seq in range(1, count + 1):
            try:
                send_one_ping(sock, dest_ip, identifier, seq)
                result = receive_one_ping(sock, identifier, seq, timeout)
            except OSError as e:
                print(f"Network error: {e}")
                result = None

            if result is None:
                print(f"Request timeout for icmp_seq {seq}")
            else:
                rtt_ms, ttl, source_ip = result
                received += 1
                rtts.append(rtt_ms)
                print(
                    f"Reply from {source_ip}: icmp_seq={seq} ttl={ttl} time={rtt_ms:.2f} ms"
                )

            if seq < count:
                time.sleep(1.0)

    # In thống kê
    loss_pct = ((count - received) / count) * 100 if count > 0 else 0.0
    print(f"\n--- {host} ping statistics ---")
    print(
        f"{count} packets transmitted, {received} received, {loss_pct:.1f}% packet loss"
    )
    if rtts:
        print(
            f"rtt min/avg/max = {min(rtts):.2f}/{sum(rtts)/len(rtts):.2f}/{max(rtts):.2f} ms"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Simple ICMP Ping using raw sockets.")
    parser.add_argument("host", help="Target hostname or IPv4 address")
    parser.add_argument("-c", "--count", type=int, default=4, help="Number of echo requests to send")
    parser.add_argument("-t", "--timeout", type=float, default=1.0, help="Timeout in seconds for each reply")
    args = parser.parse_args()
    if args.count < 1 or args.timeout <= 0:
        parser.error("count and timeout must be greater than zero")

    ping(args.host, count=args.count, timeout=args.timeout)


if __name__ == "__main__":
    main()
