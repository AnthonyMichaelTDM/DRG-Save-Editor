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
    data = LocaleBundle.model_validate_json(resource_path("base_locales.json").read_bytes())
    extra = LocaleBundle.model_validate_json(resource_path("game_locales.json").read_bytes())
    data.languages.update(extra.languages)
    data.game_terms.update(extra.game_terms)
    for language, entries in extra.translations.items():
        data.translations.setdefault(language, {}).update(entries)
    for language, entries in extra.editor_translations.items():
        data.editor_translations.setdefault(language, {}).update(entries)
    data.source = extra.source
    return data


class Localizer:
    def __init__(self, language: str):
        self.data = locale_data()
        self.catalog = game_data()
        self.set_language(language)

    def set_language(self, language: str) -> None:
        if language not in self.data.languages:
            raise ValueError(f"Unsupported language: {language}")
        self.language = language

    @staticmethod
    def language_for_locale(locale: str) -> str:
        normalized = locale.replace("_", "-").split(".", 1)[0].split("@", 1)[0]
        available = {code.casefold(): code for code in locale_data().languages}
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
