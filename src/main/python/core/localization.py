"""Official game display strings, separate from the schematic catalog."""
from functools import lru_cache

from pydantic import Field

from core.game_data import CatalogModel, CatalogSource, NameKey, game_data, resource_path


class TranslationCoverage(CatalogModel):
    required: int
    translated: int
    missing: int


class LocaleSource(CatalogSource):
    translation_coverage: dict[str, TranslationCoverage] = Field(default_factory=dict)


class LocaleBundle(CatalogModel):
    languages: dict[str, str]
    game_terms: dict[str, NameKey]
    editor_translations: dict[str, dict[str, str]]
    translations: dict[str, dict[str, str]]
    source: LocaleSource


@lru_cache(maxsize=1)
def locale_data() -> LocaleBundle:
    return LocaleBundle.model_validate_json(resource_path("base_locales.json").read_bytes())


class Localizer:
    def __init__(self, language: str):
        self.data = locale_data()
        self.catalog = game_data()
        self.set_language(language)

    def set_language(self, language: str) -> None:
        if language not in self.data.languages:
            raise ValueError(f"Unsupported language: {language}")
        self.language = language

    def official(self, key: NameKey, fallback: str) -> str:
        lookup = ":".join(key)
        return (self.data.translations[self.language].get(lookup)
                or self.data.translations["en"].get(lookup) or fallback)

    def text(self, source: str) -> str:
        key = self.data.game_terms.get(source)
        if key:
            return self.official(key, source)
        return self.data.editor_translations[self.language].get(source, source)

    def item_name(self, guid: str, fallback: str) -> str:
        key = self.catalog.item_keys.get(guid)
        return self.official(key, fallback) if key else fallback

    def weapon_name(self, source: str) -> str:
        key = self.catalog.weapon_keys.get(source)
        return self.official(key, source) if key else source

    def season_name(self, number: int) -> str:
        season = self.catalog.seasons[number]
        return f"{number} · {self.official(season.name_key, str(number))}"

    def promotion(self, source: str) -> str:
        rank, separator, level = source.partition(" ")
        return self.text(rank) + (separator + level if separator else "")
