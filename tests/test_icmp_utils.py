import struct, pytest
from src.icmp_utils import build_echo_request, checksum, parse_icmp, parse_ip_header

def test_checksum_matches_known_vector() -> None:
    assert checksum(bytes.fromhex("0001f203f4f5f6f7")) == 0x220D

def test_checksum_pads_odd_length_data() -> None:
    assert checksum(bytes.fromhex("000102")) == 0xFDFE

def test_build_echo_request_sets_checksum_and_fields() -> None:
    packet = build_echo_request(0x1234, 7, b"hello")

    assert checksum(packet) == 0
    assert parse_icmp(packet).type == 8
    parsed = parse_icmp(packet)
    assert parsed.code == 0
    assert parsed.identifier == 0x1234
    assert parsed.sequence == 7

def _ipv4_packet(payload: bytes, protocol: int = 1, options: bytes = b"") -> bytes:
    header_length = 20 + len(options)
    version_ihl = (4 << 4) | (header_length // 4)
    header = struct.pack(
        "!BBHHHBBH4s4s",
        version_ihl,
        0,
        header_length + len(payload),
        0,
        0,
        64,
        protocol,
        0,
        bytes((192, 0, 2, 1)),
        bytes((198, 51, 100, 2)),
    )
    return header + options + payload

def test_parse_ip_header_uses_ihl_with_options() -> None:
    packet = _ipv4_packet(b"\x00" * 8, options=b"\x01" * 4)
    parsed = parse_ip_header(packet)
    assert parsed.header_length == 24
    assert parsed.total_length == len(packet)
    assert parsed.source == "192.0.2.1"
    assert parsed.destination == "198.51.100.2"

def test_parse_icmp_with_ipv4_header_and_embedded_echo_request() -> None:
    original_echo = build_echo_request(0x4321, 9, b"data")
    original_packet = _ipv4_packet(original_echo)
    time_exceeded = struct.pack("!BBHI", 11, 0, 0, 0) + original_packet[:28]
    received_packet = _ipv4_packet(time_exceeded)
    parsed = parse_icmp(received_packet)

    assert parsed.type == 11
    assert parsed.code == 0
    assert parsed.identifier is None
    assert parsed.embedded_ip is not None
    assert parsed.embedded_ip.destination == "198.51.100.2"
    assert parsed.embedded_icmp_type == 8
    assert parsed.embedded_identifier == 0x4321
    assert parsed.embedded_sequence == 9

def test_parse_port_unreachable_with_embedded_udp_packet() -> None:
    original_packet = _ipv4_packet(b"\x00" * 8, protocol=17)
    port_unreachable = struct.pack("!BBHI", 3, 3, 0, 0) + original_packet[:28]

    parsed = parse_icmp(_ipv4_packet(port_unreachable))

    assert parsed.type == 3
    assert parsed.code == 3
    assert parsed.embedded_ip is not None
    assert parsed.embedded_ip.protocol == 17
    assert parsed.embedded_icmp_type is None

@pytest.mark.parametrize(
    ("packet", "message"),
    [
        (b"\x45" * 19, "shorter than its minimum header"),
        (b"\x65" + b"\x00" * 19, "expected IPv4 packet"),
        (b"\x44" + b"\x00" * 19, "IHL is smaller"),
    ],
)
def test_parse_ip_header_rejects_invalid_header(packet: bytes, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_ip_header(packet)

def test_parse_icmp_rejects_truncated_message() -> None:
    with pytest.raises(ValueError, match="8-byte header"):
        parse_icmp(b"\x08\x00\x00")
