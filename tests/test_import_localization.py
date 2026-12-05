import copy
from pathlib import Path
import struct

from tools.import_localization import build_locales


def locres(root, language, value):
    def text(value):
        raw = value.encode("utf-8") + b"\0"
        return struct.pack("<i", len(raw)) + raw
    entry = (struct.pack("<iiI", 1, 1, 0) + text("")
             + struct.pack("<iI", 1, 0) + text("TestName")
             + struct.pack("<Ii", 0, 0))
    strings = struct.pack("<i", 1) + text(value) + struct.pack("<i", 1)
    path = root / "FSD/Content/Localization/Game" / language / "Game.locres"
    path.parent.mkdir(parents=True)
    path.write_bytes(bytes.fromhex("0e147475674a03fc4a15909dc3377f1b")
                     + struct.pack("<Bq", 2, 25 + len(entry)) + entry + strings)


def test_translation_import_preserves_catalog_and_official_text(tmp_path):
    locres(tmp_path, "en", "Official Name")
    locres(tmp_path, "de", "Offizieller Name")
    catalog = {"source": {"format": "test"}, "item_keys": {"GUID": ["", "TestName"]},
               "weapon_keys": {}, "seasons": {}}
    original = copy.deepcopy(catalog)
    ui = {"languages": {"en": "English", "de": "Deutsch"}, "game_terms": {},
          "editor_translations": {"en": {"Save": "Save"}, "de": {"Save": "Speichern"}}}
    bundle = build_locales([tmp_path], catalog, ui, ["en", "de"])
    assert bundle["translations"]["de"][":TestName"] == "Offizieller Name"
    assert bundle["editor_translations"]["de"]["Save"] == "Speichern"
    assert bundle["source"]["translation_coverage"]["de"] == {
        "required": 1, "translated": 1, "missing": 0,
    }
    assert catalog == original

    base = build_locales([tmp_path], catalog, ui, ["en"])
    original_base = copy.deepcopy(base)
    patch = build_locales([tmp_path], catalog, ui, ["en", "de"], base)
    assert patch["languages"] == {"de": "Deutsch"}
    assert patch["translations"] == {"de": {":TestName": "Offizieller Name"}}
    assert patch["editor_translations"] == {"de": {"Save": "Speichern"}}
    assert patch["source"]["translation_coverage"] == bundle["source"]["translation_coverage"]
    assert base == original_base
    assert catalog == original
