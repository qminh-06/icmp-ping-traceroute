from dataclasses import dataclass
import struct

@dataclass(frozen=True)
class IPv4Header:
    header_length: int
    total_length: int
    ttl: int
    protocol: int
    source: str
    destination: str

@dataclass(frozen=True)
class ICMPMessage:
    """An ICMP header and, for errors, details from the quoted packet."""
    type: int
    code: int
    identifier: int | None
    sequence: int | None
    embedded_ip: IPv4Header | None = None
    embedded_icmp_type: int | None = None
    embedded_icmp_code: int | None = None
    embedded_identifier: int | None = None
    embedded_sequence: int | None = None
    embedded_source_port: int | None = None
    embedded_destination_port: int | None = None

def checksum(data: bytes) -> int:
    """Return the 16-bit Internet checksum for data."""
    if len(data) % 2:
        data += b"\x00"
    total = sum((data[index] << 8) | data[index + 1] for index in range(0, len(data), 2))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF

def build_echo_request(identifier: int, sequence: int, payload: bytes) -> bytes:
    """Build an ICMP Echo Request with its checksum populated."""
    header = struct.pack("!BBHHH", 8, 0, 0, identifier, sequence)
    packet = header + payload
    packet_checksum = checksum(packet)
    return struct.pack("!BBHHH", 8, 0, packet_checksum, identifier, sequence) + payload

def parse_ip_header(packet: bytes) -> IPv4Header:
    """Parse an IPv4 header, using IHL to locate the payload."""
    if len(packet) < 20:
        raise ValueError("IPv4 packet is shorter than its minimum header")
    version_ihl, _, total_length, _, _, ttl, protocol, _, source, destination = (struct.unpack("!BBHHHBBH4s4s", packet[:20]))
    version = version_ihl >> 4
    header_length = (version_ihl & 0x0F) * 4
    if version != 4:
        raise ValueError(f"expected IPv4 packet, got IP version {version}")
    if header_length < 20:
        raise ValueError("IPv4 IHL is smaller than the minimum header")
    if len(packet) < header_length:
        raise ValueError("IPv4 packet is shorter than its IHL")
    return IPv4Header(
        header_length=header_length,
        total_length=total_length,
        ttl=ttl,
        protocol=protocol,
        source=".".join(str(octet) for octet in source),
        destination=".".join(str(octet) for octet in destination),
    )

def parse_icmp(packet: bytes) -> ICMPMessage:
    """Parse an ICMP message, optionally preceded by an IPv4 header."""
    offset = 0
    if packet and packet[0] >> 4 == 4:
        offset = parse_ip_header(packet).header_length
    if len(packet) - offset < 8:
        raise ValueError("ICMP message is shorter than its 8-byte header")

    message_type, code, _, identifier, sequence = struct.unpack("!BBHHH", packet[offset : offset + 8])
    is_echo = message_type in (0, 8)
    embedded_ip = None
    embedded_type = None
    embedded_code = None
    embedded_identifier = None
    embedded_sequence = None
    embedded_source_port = None
    embedded_destination_port = None

    if message_type in (3, 11) and len(packet) - offset > 8:
        # ICMP errors quote the original IP header and at least part of its payload.
        embedded_packet = packet[offset + 8 :]
        embedded_ip = parse_ip_header(embedded_packet)
        embedded_offset = embedded_ip.header_length
        if embedded_ip.protocol == 1 and len(embedded_packet) - embedded_offset >= 8:
            (embedded_type, embedded_code, _, embedded_identifier, embedded_sequence,) = struct.unpack("!BBHHH", embedded_packet[embedded_offset : embedded_offset + 8],)
            if embedded_type not in (0, 8):
                embedded_identifier = None
                embedded_sequence = None
        elif embedded_ip.protocol == 17 and len(embedded_packet) - embedded_offset >= 8:
            embedded_source_port, embedded_destination_port = struct.unpack(
                "!HH", embedded_packet[embedded_offset : embedded_offset + 4]
            )

    return ICMPMessage(
        type=message_type,
        code=code,
        identifier=identifier if is_echo else None,
        sequence=sequence if is_echo else None,
        embedded_ip=embedded_ip,
        embedded_icmp_type=embedded_type,
        embedded_icmp_code=embedded_code,
        embedded_identifier=embedded_identifier,
        embedded_sequence=embedded_sequence,
        embedded_source_port=embedded_source_port,
        embedded_destination_port=embedded_destination_port,
    )
