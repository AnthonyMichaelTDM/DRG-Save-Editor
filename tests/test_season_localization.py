from pathlib import Path
import struct

import pytest
from PySide6.QtCore import Qt

from core.controller import Controller
from core.file_parser import Parser
from core.file_writer import make_save_file, write_season_data
from core.game_data import Localizer
from core.season import season_positions
from core.state_manager import Stats
from core.view import EditorUI
from definitions import SEASON_GUIDS
from helpers.enums import Status


SEASON7 = "FFBB9B9722B47B46B3E678CB06EBE1EC"
TRICK_SHOT = "150E6FF53A8AD3478D90928744B3C5EB"


def with_season7(save_data):
    # The repository fixtures predate S7. Replace a known season identifier;
    # this exercises the real single/multi-season serialization, not a live S7 save.
    return save_data.replace(bytes.fromhex(SEASON_GUIDS[5]), bytes.fromhex(SEASON7))


@pytest.mark.parametrize("filename,season", [
    ("sample.sav", 5),
    ("sample_issue97.sav", 4),
    ("sample_missing_all_but_one_season.sav", 1),
])
def test_season7_writes_only_tagged_values(filename, season):
    original = (Path("tests") / filename).read_bytes().replace(
        bytes.fromhex(SEASON_GUIDS[season]), bytes.fromhex(SEASON7))
    state = Stats()
    state.season_data = Parser.get_season_data(original)
    state.season_data[7] = {"xp": 123456, "scrip": 42}
    xp, scrip = season_positions(original, SEASON7)
    expected = bytearray(original)
    struct.pack_into("<i", expected, xp, 123456)
    struct.pack_into("<i", expected, scrip, 42)
    output = write_season_data(state, original)
    assert output == bytes(expected)
    assert Parser.get_one_season_data(output, SEASON7) == {"xp": 123456, "scrip": 42}


def test_malformed_season_does_not_write_arbitrary_offsets(save_data):
    original = with_season7(save_data)
    xp, _ = season_positions(original, SEASON7)
    malformed = original[:xp - 28] + b"ZZ" + original[xp - 26:]
    state = Stats()
    state.season_data = {7: {"xp": 1, "scrip": 1}}
    with pytest.raises(ValueError, match="missing XP"):
        Parser.get_one_season_data(malformed, SEASON7)
    with pytest.raises(ValueError, match="missing XP"):
        write_season_data(state, malformed)
