import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from core.game_data import GameData, game_data
from core.file_writer import make_save_file
from core.state_manager import Stats
from helpers.enums import Category, Status


@pytest.mark.parametrize("cost", [-1, "100", True, 1.5])
def test_catalog_rejects_invalid_forging_cost(cost):
    raw = json.loads(Path("game_data.json").read_text(encoding="utf-8"))
    item = next(iter(raw["items"]["Weapons"].values()))
    item["cost"]["credits"] = cost
    with pytest.raises(ValidationError, match="credits"):
        GameData.model_validate(raw)


def test_catalog_reports_unknown_fields_instead_of_silently_using_defaults():
    raw = json.loads(Path("game_data.json").read_text(encoding="utf-8"))
    item = next(iter(raw["items"]["Weapons"].values()))
    item["cost"]["credit"] = item["cost"].pop("credits")
    with pytest.raises(ValidationError, match="credit"):
        GameData.model_validate(raw)


def test_cosmetic_core_keeps_cost_and_identity_through_save(save_data):
    state = Stats()
    state.parse_data(save_data)
    guid, schematic = next(iter(game_data().items[Category.COSMETIC_BEARD].items()))
    state.set_overclocks_to_unforged([guid])
    core = next(core for core in state.get_unforged_overclocks() if core.guid == guid)
    assert core.weapon == ""
    assert core.cost.credits == schematic.cost.credits > 0
    assert core.cost.bismor == schematic.cost.bismor
    output = make_save_file(save_data, state)
    reread = Stats()
    reread.parse_data(output)
    restored = next(core for core in reread.get_unforged_overclocks() if core.guid == guid)
    assert restored == core
    assert reread.guid_dict[guid].status == Status.UNFORGED
