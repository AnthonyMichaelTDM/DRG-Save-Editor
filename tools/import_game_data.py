"""Import DRG's cooked UE4 schematic assets and official Game.locres strings.

Use repak to extract OSB_*, OC_*, VAN_*, SKN_*, VP_* and Season_0* asset/uexp
pairs, plus FSD/Content/Localization/Game, into one or more input directories.
Only Schematic exports are imported: cosmetic IDs are NOT forgeable core IDs.
The output is new JSON; review it before replacing the bundled catalog.
"""
import argparse
import re
from collections import defaultdict
from functools import lru_cache
import hashlib
import io
import json
from pathlib import Path
import struct


def integer(stream, fmt="<i"):
    size = struct.calcsize(fmt)
    return struct.unpack(fmt, stream.read(size))[0]


def fstring(stream):
    length = integer(stream)
    size = length if length >= 0 else -length * 2
    return stream.read(size).decode("utf-8" if length >= 0 else "utf-16-le").rstrip("\0")


def read_locres(path):
    stream = io.BytesIO(path.read_bytes())
    if stream.read(16) != bytes.fromhex("0e147475674a03fc4a15909dc3377f1b"):
        raise ValueError(f"Unsupported localization format: {path}")
    version = integer(stream, "<B")
    if version not in (2, 3):
        raise ValueError(f"Unsupported localization version {version}")
    offset = integer(stream, "<q")
    entries_offset = stream.tell()
    stream.seek(offset)
    strings = []
    for _ in range(integer(stream)):
        strings.append(fstring(stream))
        integer(stream)  # reference count
    stream.seek(entries_offset)
    integer(stream)  # entry count
    result = {}
    for _ in range(integer(stream)):
        integer(stream)  # namespace hash
        namespace = fstring(stream)
        for _ in range(integer(stream)):
            integer(stream)  # key hash
            key = fstring(stream)
            source_hash = integer(stream, "<I")
            result[(namespace, key)] = (source_hash, strings[integer(stream)])
    return result


class Asset:
    """Read tagged properties in DRG's cooked UE4.27 metadata, not mesh data."""

    def __init__(self, path):
        self.path = path
        header = path.read_bytes()
        if header[:8] != bytes.fromhex("c1832a9ef9ffffff"):
            raise ValueError(f"Unsupported asset header: {path}")
        stream = io.BytesIO(header)
        count, offset = struct.unpack_from("<2i", header, 41)
        stream.seek(offset)
        self.names = []
        for _ in range(count):
            self.names.append(fstring(stream))
            stream.read(4)
        ec, eo, ic, io_offset = struct.unpack_from("<4i", header, 57)
        self.imports = [struct.unpack_from("<7i", header, io_offset + i * 28) for i in range(ic)]
        data = path.with_suffix(".uexp").read_bytes()
        self.exports = []
        for i in range(ec):
            fields = struct.unpack_from("<6i", header, eo + i * 104)
            size, position = struct.unpack_from("<2q", header, eo + i * 104 + 28)
            start = position - len(header)
            if start < 0 or start + size > len(data):
                raise ValueError(f"Invalid export bounds: {path}")
            self.exports.append({"class": self.reference(fields[0]),
                                 "name": self.names[fields[4]],
                                 "data": data[start:start + size]})

    def reference(self, index):
        if index >= 0:
            return index
        entry = self.imports[-index - 1]
        name = self.names[entry[5]]
        return f"{self.reference(entry[4])}.{name}" if entry[4] < 0 else name

    def properties(self, export):
        stream = io.BytesIO(export["data"])
        result = {}
        while stream.tell() + 8 <= len(export["data"]):
            name = self.names[integer(stream)]
            stream.read(4)
            if name == "None":
                break
            kind = self.names[integer(stream)]
            stream.read(4)
            size = integer(stream)
            stream.read(4)  # array index
            metadata = None
            if kind == "StructProperty":
                metadata = self.names[integer(stream)]
                stream.read(20)
            elif kind in ("ArrayProperty", "SetProperty", "ByteProperty", "EnumProperty"):
                metadata = self.names[integer(stream)]
                stream.read(4)
            elif kind == "MapProperty":
                metadata = self.names[integer(stream)]
                stream.read(4)
                metadata = (metadata, self.names[integer(stream)])
                stream.read(4)
            elif kind == "BoolProperty":
                metadata = bool(integer(stream, "<B"))
            if integer(stream, "<B"):
                stream.read(16)
            value = stream.read(size)
            if len(value) != size:
                raise ValueError(f"Truncated property {name}: {self.path}")
            result[name] = (kind, metadata, value)
        return result

    def value(self, properties, name):
        kind, metadata, data = properties[name]
        if kind == "ObjectProperty":
            return self.reference(struct.unpack("<i", data)[0])
        if kind == "IntProperty":
            return struct.unpack("<i", data)[0]
        if kind == "StructProperty" and metadata == "Guid":
            return data.hex().upper()
        return data

    def text_key(self, property_value, english):
        stream = io.BytesIO(property_value[2])
        stream.read(4)
        history = integer(stream, "<B")
        if history == 0:
            namespace, key, source = fstring(stream), fstring(stream), fstring(stream)
            return (namespace, key), source
        if history == 11:
            table = self.names[integer(stream)].split(".")[0].rsplit("/", 1)[-1]
            stream.read(4)
            key = fstring(stream)
            matches = [k for k in english if k[1] == key]
            if (table, key) in english:
                matches = [(table, key)]
            if len(matches) == 1:
                return matches[0], english[matches[0]][1]
        raise ValueError(f"Unresolved localized name in {self.path}")


CATEGORY_NAMES = {
    "SCAT_Vanity_Beard": "Cosmetic - Beard",
    "SCAT_Vanity_Headwear": "Cosmetic - Headwear",
    "SCAT_Vanity_Moustache": "Cosmetic - Moustache",
    "SCAT_Vanity_Sideburn": "Cosmetic - Sideburns",
    "SCAT_Vanity_VictoryPose": "Victory Moves",
    "SCAT_Vanity_WeaponSkin": "Weapon Skins",
}
RESOURCE_NAMES = {"RES_Credits": "credits", "RES_CARVED_Bismor": "bismor",
                  "RES_VEIN_Croppa": "croppa", "RES_EMBED_Enor": "enor",
                  "RES_EMBED_Jadiz": "jadiz", "RES_CARVED_Magnite": "magnite",
                  "RES_CARVED_Umanite": "umanite"}


def resolve_name_key(text, english, text_index, localizations, languages, previous_weapon_keys):
    known = previous_weapon_keys.get(text)
    if known is not None:
        key = tuple(known)
        if key not in english or english[key][1] != text:
            raise ValueError(f"Saved localization key no longer matches {text!r}")
        return key

    # Historic catalog used single quotes around weapon brand names.
    normalized = text.replace("'", '"')
    candidates = [key for key in text_index[text.casefold()] if english[key][1] == text]
    if not candidates:
        candidates = text_index[text.casefold()] or text_index[normalized.casefold()]
    if not candidates:
        raise ValueError(f"No official name for {text!r}")
    if len(candidates) > 1:
        translations = {
            tuple(localizations[lang].get(key, english[key])[1] for lang in languages)
            for key in candidates
        }
        if len(translations) > 1:
            raise ValueError(f"Ambiguous official name: {text!r}")
    return candidates[0]


def build_catalog(inputs, previous, languages, previous_weapon_keys=None):
    paths = {}
    loc_paths = {}
    for base in inputs:
        for path in (base / "FSD/Content").rglob("*.uasset"):
            paths["/Game/" + path.relative_to(base / "FSD/Content").as_posix()[:-7]] = path
        for path in (base / "FSD/Content/Localization/Game").glob("*/Game.locres"):
            loc_paths[path.parent.name] = path
    localizations = {lang: read_locres(loc_paths[lang]) for lang in languages}
    english = localizations["en"]
    old = {guid: (category, item) for category, items in previous.items() for guid, item in items.items()}
    text_index = defaultdict(list)
    for key, (_, text) in english.items():
        text_index[text.casefold()].append(key)

    @lru_cache(maxsize=None)
    def asset(reference):
        return Asset(paths[reference.split(".")[0]])

    def resolve(owner, reference):
        if isinstance(reference, int):
            return owner, owner.exports[reference - 1]
        target = asset(reference)
        return target, next(e for e in target.exports if e["name"] == reference.split(".")[-1])

    catalog = defaultdict(dict)
    item_keys = {}
    weapon_keys = {}
    for key, path in sorted(paths.items()):
        if not path.name.startswith(("OSB_", "VAN_", "SKN_", "VP_")):
            continue
        owner = asset(key)
        exports = [(e, owner.properties(e)) for e in owner.exports if e["class"] == "/Script/FSD.Schematic"]
        if not exports:
            continue
        bank_weapon = next((old[owner.value(p, "SaveGameID")][1].get("weapon")
                            for _, p in exports if owner.value(p, "SaveGameID") in old
                            and old[owner.value(p, "SaveGameID")][0] == "Weapons"), None)
        for export, properties in exports:
            category = owner.value(properties, "Category").rsplit(".", 1)[-1]
            category = "Weapons" if category.startswith("SCAT_OC_") else CATEGORY_NAMES[category]
            guid = owner.value(properties, "SaveGameID")
            dwarf = owner.value(properties, "UsedByCharacter").rsplit(".", 1)[-1].removesuffix("ID")
            item_owner, item_export = resolve(owner, owner.value(properties, "Item"))
            item_properties = item_owner.properties(item_export)
            link = {"Weapons": "Overclock", "Victory Moves": "VictoryPose",
                    "Weapon Skins": "Skin"}.get(category, "Item")
            target, target_export = resolve(item_owner, item_owner.value(item_properties, link))
            target_properties = target.properties(target_export)
            text_property = {"Weapons": "Name", "Victory Moves": "Title",
                             "Weapon Skins": "SkinName"}.get(category, "ItemName")
            text_key, source = target.text_key(target_properties[text_property], english)
            name = english.get(text_key, (0, source))[1]
            if text_key not in english:
                raise ValueError(f"Missing English localization: {text_key}")
            item = {"dwarf": dwarf, "name": name}
            if category == "Weapons":
                if not bank_weapon:
                    raise ValueError(f"Unknown weapon bank: {path}")
                weapon_key = resolve_name_key(
                    bank_weapon, english, text_index, localizations, languages,
                    previous_weapon_keys or {},
                )
                item["weapon"] = english[weapon_key][1]
                weapon_keys[item["weapon"]] = weapon_key
            costs = io.BytesIO(properties["CraftingCost"][2])
            removed = integer(costs)
            if removed:
                raise ValueError(f"Unexpected removed crafting costs: {path}")
            item["cost"] = {}
            for _ in range(integer(costs)):
                resource = owner.reference(integer(costs)).rsplit(".", 1)[-1]
                item["cost"][RESOURCE_NAMES[resource]] = integer(costs)
            item["asset"] = str(target.path.relative_to(next(base for base in inputs if target.path.is_relative_to(base)))).replace("\\", "/")
            catalog[category][guid] = item
            item_keys[guid] = text_key
    missing = set(old) - {guid for items in catalog.values() for guid in items}
    if missing:
        raise ValueError(f"Existing schematics missing from extracted resources: {sorted(missing)}")
    seasons = {}
    for key, path in sorted(paths.items()):
        if not re.fullmatch(r"Season_\d{2}", path.stem) or path.stem == "Season_00":
            continue
        owner = asset(key)
        export = next(e for e in owner.exports if e["name"] == path.stem)
        properties = owner.properties(export)
        number = owner.value(properties, "SeasonNumber")
        if number < 1:
            continue
        text_key, source = owner.text_key(properties["SeasonName"], english)
        seasons[str(number)] = {"guid": owner.value(properties, "SaveGameID"), "name_key": list(text_key)}
    return {"source": {"format": "DRG UE4.27 cooked assets / Game.locres",
                       "localization_sha256": {lang: hashlib.sha256(loc_paths[lang].read_bytes()).hexdigest() for lang in languages}},
            "seasons": seasons, "items": dict(catalog),
            "item_keys": {k: list(v) for k, v in item_keys.items()},
            "weapon_keys": {k: list(v) for k, v in weapon_keys.items()}}, localizations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, action="append", required=True)
    parser.add_argument("--previous", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--locales-output", type=Path,
                        help="Write new locales to a separate runtime bundle")
    parser.add_argument("--ui", type=Path, default=Path("localization.json"))
    parser.add_argument("--editor-locales", type=Path, default=Path("editor_locales.json"))
    args = parser.parse_args()
    ui = json.loads(args.ui.read_text(encoding="utf-8"))
    editor_locales = json.loads(args.editor_locales.read_text(encoding="utf-8"))
    ui["editor_translations"].update(editor_locales)
    previous_data = json.loads(args.previous.read_text(encoding="utf-8"))
    previous = previous_data.get("items", previous_data)
    base_languages = set(previous_data.get("languages", {}))
    language_order = list(ui["languages"])
    base_language_order = [lang for lang in language_order if lang in base_languages]
    additional_language_order = [lang for lang in language_order if lang not in base_languages]
    if base_languages - set(language_order):
        raise ValueError("localization.json must retain every language in --previous")
    if set(editor_locales) != set(additional_language_order):
        raise ValueError("Editor locale translations must match the new locales in localization.json")
    editor_keys = set(ui["editor_translations"]["en"])
    for language, entries in editor_locales.items():
        if set(entries) != editor_keys:
            raise ValueError(f"Incomplete editor translations for {language}")
    if args.locales_output and (not base_language_order or not additional_language_order):
        raise ValueError("--locales-output requires existing base locales and at least one new locale")

    catalog, localizations = build_catalog(
        args.input, previous, language_order, previous_data.get("weapon_keys", {})
    )
    localization_hashes = dict(catalog["source"]["localization_sha256"])
    required = {tuple(key) for group in (catalog["item_keys"], catalog["weapon_keys"], ui["game_terms"])
                for key in group.values()}
    required.update(tuple(season["name_key"]) for season in catalog["seasons"].values())
    catalog.update(ui)
    translations = {lang: {namespace + ":" + key: entries[(namespace, key)][1]
                           for namespace, key in sorted(required) if (namespace, key) in entries}
                    for lang, entries in localizations.items()}
    coverage = {lang: {"required": len(required),
                       "translated": sum(key in entries for key in required),
                       "missing": sum(key not in entries for key in required)}
                for lang, entries in localizations.items()}
    catalog["source"]["translation_coverage"] = coverage

    if args.locales_output:
        catalog["languages"] = {lang: ui["languages"][lang] for lang in base_language_order}
        catalog["editor_translations"] = {
            lang: ui["editor_translations"][lang] for lang in base_language_order
        }
        catalog["translations"] = {lang: translations[lang] for lang in base_language_order}
        catalog["source"]["localization_sha256"] = {
            lang: catalog["source"]["localization_sha256"][lang]
            for lang in base_language_order
        }

        previous_terms = previous_data.get("game_terms", {})
        additional_terms = {source: key for source, key in ui["game_terms"].items()
                            if source not in previous_terms}
        additional_term_keys = {":".join(key) for key in additional_terms.values()}
        locale_translations = {
            lang: translations[lang] for lang in additional_language_order
        }
        for lang in base_language_order:
            extra = {key: translations[lang][key] for key in additional_term_keys
                     if key in translations[lang]}
            if extra:
                locale_translations[lang] = extra

        locale_bundle = {
            "languages": {
                lang: ui["languages"][lang] for lang in additional_language_order
            },
            "game_terms": additional_terms,
            "translations": locale_translations,
            "editor_translations": {
                lang: ui["editor_translations"][lang]
                for lang in additional_language_order
            },
            "source": {
                "format": catalog["source"]["format"],
                "localization_sha256": {
                    lang: localization_hashes[lang]
                    for lang in additional_language_order
                },
                "translation_coverage": coverage,
            },
        }
        with args.locales_output.open("x", encoding="utf-8") as stream:
            json.dump(locale_bundle, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    else:
        catalog["translations"] = translations

    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(catalog, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps({"seasons": list(catalog["seasons"]),
                      "items": {k: len(v) for k, v in catalog["items"].items()},
                      "locales": coverage}, ensure_ascii=False))


if __name__ == "__main__":
    main()
