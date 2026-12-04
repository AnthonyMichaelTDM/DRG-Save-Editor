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
        data = json.load(stream)
    with resource_path("game_locales.json").open(encoding="utf-8") as stream:
        locales = json.load(stream)
    data["languages"].update(locales["languages"])
    data["game_terms"].update(locales["game_terms"])
    for section in ("translations", "editor_translations"):
        for language, entries in locales[section].items():
            data[section].setdefault(language, {}).update(entries)
    data["locale_source"] = locales["source"]
    return data


class Localizer:
    def __init__(self, language: str):
        self.data = game_data()
        self.set_language(language)

    def set_language(self, language: str) -> None:
        if language not in self.data["languages"]:
            raise ValueError(f"Unsupported language: {language}")
        self.language = language

    @staticmethod
    def language_for_locale(locale: str) -> str:
        normalized = locale.replace("_", "-").split(".", 1)[0].split("@", 1)[0]
        available = {code.casefold(): code for code in game_data()["languages"]}
        exact = available.get(normalized.casefold())
        if exact:
            return exact
        language, _, region = normalized.partition("-")
        language = language.casefold()
        region = region.upper()
        if language == "zh":
            return "zh-TW" if region in ("TW", "HK", "MO", "HANT") else "zh-CN"
        if language == "es":
            return "es-ES" if region == "ES" else "es-419"
        if language == "pt":
            return "pt-BR"
        return available.get(language, "en")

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
