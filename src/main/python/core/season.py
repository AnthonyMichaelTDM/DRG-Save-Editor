"""Locate the same tagged integer properties for season reads and writes."""
import struct


def season_positions(save_data: bytes, guid: str) -> tuple[int, int]:
    start = save_data.find(bytes.fromhex(guid))
    if start < 0:
        raise LookupError("Season missing")
    positions = []
    for name in (b"XP\0", b"Tokens\0"):
        tag = (struct.pack("<i", len(name)) + name
               + b"\x0c\0\0\0IntProperty\0"
               + struct.pack("<ii", 4, 0) + b"\0")
        # Single-season saves omit the array-entry header found in multi-season saves.
        position = save_data.find(tag, start + 16, start + 256)
        if position < 0 or position + len(tag) + 4 > len(save_data):
            raise ValueError(f"Malformed season {guid}: missing {name[:-1].decode()}")
        positions.append(position + len(tag))
    return positions[0], positions[1]
