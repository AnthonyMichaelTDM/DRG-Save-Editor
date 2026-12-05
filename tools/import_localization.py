"""Build display translations without modifying schematic identities or costs."""
import argparse
import hashlib
import json
from pathlib import Path

from tools.import_game_data import read_locres


def build_locales(inputs, catalog, ui, languages, base=None):
    paths = {}
    for root in inputs:
        for path in sorted((root / "FSD/Content/Localization/Game").glob("*/Game.locres")):
            paths[path.parent.name] = path
    required = {tuple(key) for group in (catalog["item_keys"], catalog["weapon_keys"], ui["game_terms"])
                for key in group.values()}
    required.update(tuple(season["name_key"]) for season in catalog["seasons"].values())
    editor_keys = set(ui["editor_translations"]["en"])
    translations, coverage, hashes = {}, {}, {}
    for lang in languages:
        if lang not in ui["languages"]:
            raise ValueError(f"Unsupported language: {lang}")
        if set(ui["editor_translations"].get(lang, {})) != editor_keys:
            raise ValueError(f"Incomplete editor translations for {lang}")
        if lang not in paths:
            raise ValueError(f"Missing Game.locres for {lang}")
        entries = read_locres(paths[lang])
        translations[lang] = {namespace + ":" + key: entries[(namespace, key)][1]
                              for namespace, key in sorted(required) if (namespace, key) in entries}
        count = len(translations[lang])
        coverage[lang] = {"required": len(required), "translated": count, "missing": len(required) - count}
        hashes[lang] = hashlib.sha256(paths[lang].read_bytes()).hexdigest()
    data = {
        "languages": {lang: ui["languages"][lang] for lang in languages},
        "game_terms": ui["game_terms"],
        "editor_translations": {lang: ui["editor_translations"][lang] for lang in languages},
        "translations": translations,
        "source": {"format": catalog["source"]["format"], "localization_sha256": hashes,
                   "translation_coverage": coverage},
    }
    if base is not None:
        for section in ("languages", "game_terms"):
            data[section] = {key: value for key, value in data[section].items()
                             if base[section].get(key) != value}
        for section in ("translations", "editor_translations"):
            data[section] = {
                lang: {key: value for key, value in entries.items()
                       if base[section].get(lang, {}).get(key) != value}
                for lang, entries in data[section].items()
            }
            data[section] = {lang: entries for lang, entries in data[section].items() if entries}
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, action="append", required=True)
    parser.add_argument("--catalog", type=Path, default=Path("game_data.json"))
    parser.add_argument("--ui", type=Path, default=Path("localization.json"))
    parser.add_argument("--editor-locales", type=Path)
    parser.add_argument("--base-locales", type=Path)
    parser.add_argument("--languages", nargs="+")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    ui = json.loads(args.ui.read_text(encoding="utf-8"))
    if args.editor_locales:
        ui["editor_translations"].update(json.loads(args.editor_locales.read_text(encoding="utf-8")))
    base = json.loads(args.base_locales.read_text(encoding="utf-8")) if args.base_locales else None
    data = build_locales(args.input, catalog, ui, args.languages or list(ui["languages"]), base)
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps(data["source"]["translation_coverage"]))


if __name__ == "__main__":
    main()
