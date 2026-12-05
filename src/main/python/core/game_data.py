"""Validated schematic identities, forging costs and asset provenance."""
from functools import lru_cache
from pathlib import Path
import sys
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from helpers.enums import Category, Dwarf


Guid = Annotated[str, Field(pattern=r"^[0-9A-F]{32}$")]
NameKey = tuple[str, str]
Amount = Annotated[int, Field(ge=0, strict=True)]


class CatalogModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CraftingCost(CatalogModel):
    credits: Amount = 0
    bismor: Amount = 0
    croppa: Amount = 0
    enor: Amount = 0
    jadiz: Amount = 0
    magnite: Amount = 0
    umanite: Amount = 0


class Schematic(CatalogModel):
    dwarf: Dwarf
    name: str
    cost: CraftingCost
    asset: str
    weapon: str | None = None


class Season(CatalogModel):
    guid: Guid
    name_key: NameKey


class CatalogSource(CatalogModel):
    format: str
    localization_sha256: dict[str, str]


class GameData(CatalogModel):
    source: CatalogSource
    seasons: dict[int, Season]
    items: dict[Category, dict[Guid, Schematic]]
    item_keys: dict[Guid, NameKey]
    weapon_keys: dict[str, NameKey]


def resource_path(name: str) -> Path:
    base = Path(sys._MEIPASS) if hasattr(sys, "_MEIPASS") else Path(__file__).resolve().parents[4]
    return base / name


@lru_cache(maxsize=1)
def game_data() -> GameData:
    return GameData.model_validate_json(resource_path("game_data.json").read_bytes())
