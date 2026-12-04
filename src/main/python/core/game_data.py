"""Bundled, language-independent game identities and official display text."""
from functools import lru_cache
import json
from pathlib import Path
import sys


def resource_path(name: str) -> Path:
    base = Path(sys._MEIPASS) if hasattr(sys, "_MEIPASS") else Path(__file__).resolve().parents[4]
    return base / name


@lru_cache(maxsize=1)
def game_data() -> dict:
    with resource_path("game_data.json").open(encoding="utf-8") as stream:
        return json.load(stream)


class Localizer:
    def __init__(self, language: str):
        self.data = game_data()
        self.set_language(language)

    def set_language(self, language: str) -> None:
        if language not in self.data["languages"]:
            raise ValueError(f"Unsupported language: {language}")
        self.language = language

    def official(self, key: list[str], fallback: str) -> str:
        lookup = ":".join(key)
        return (self.data["translations"][self.language].get(lookup)
                or self.data["translations"]["en"].get(lookup) or fallback)

    def text(self, source: str) -> str:
        key = self.data["game_terms"].get(source)
        if key:
            return self.official(key, source)
        return self.data["editor_translations"][self.language].get(source, source)

    def item_name(self, guid: str, fallback: str) -> str:
        key = self.data["item_keys"].get(guid)
        return self.official(key, fallback) if key else fallback

    def weapon_name(self, source: str) -> str:
        key = self.data["weapon_keys"].get(source)
        return self.official(key, source) if key else source

    def season_name(self, number: int) -> str:
        season = self.data["seasons"][str(number)]
        return f"{number} · {self.official(season['name_key'], str(number))}"

    def promotion(self, source: str) -> str:
        rank, separator, level = source.partition(" ")
        return self.text(rank) + (separator + level if separator else "")
