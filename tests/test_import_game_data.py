import struct

import pytest

from tools.extract_game_assets import catalog_entries, extract
from tools.import_game_data import build_catalog, read_locres, resolve_name_key


def test_saved_weapon_key_disambiguates_localized_duplicate():
    shared_text = "Deepcore GK2"
    first = ("", "18CF5764481048BC5609CC9BA0DBD994")
    second = ("", "DUPLICATE")
    english = {first: (0, shared_text), second: (0, shared_text)}
    text_index = {shared_text.casefold(): [first, second]}
    localizations = {
        "de": {
            first: (0, "Deepcore GK2 offiziell A"),
            second: (0, "Deepcore GK2 offiziell B"),
        }
    }

    assert resolve_name_key(
        shared_text, english, text_index, localizations, ["de"],
        {shared_text: list(first)},
    ) == first


def test_unknown_ambiguous_weapon_name_still_fails_closed():
    shared_text = "Deepcore GK2"
    first = ("", "18CF5764481048BC5609CC9BA0DBD994")
    second = ("", "DUPLICATE")
    english = {first: (0, shared_text), second: (0, shared_text)}
    text_index = {shared_text.casefold(): [first, second]}
    localizations = {
        "de": {
            first: (0, "Deepcore GK2 offiziell A"),
            second: (0, "Deepcore GK2 offiziell B"),
        }
    }

    with pytest.raises(ValueError, match="Ambiguous official name"):
        resolve_name_key(shared_text, english, text_index, localizations, ["de"], {})


def empty_locres(root):
    path = root / "FSD/Content/Localization/Game/en/Game.locres"
    path.parent.mkdir(parents=True)
    path.write_bytes(bytes.fromhex("0e147475674a03fc4a15909dc3377f1b")
                     + struct.pack("<Bqiii", 2, 33, 0, 0, 0))
    return path


def test_metadata_selection_preserves_linux_paths_and_excludes_meshes():
    wanted = [
        "FSD/Content/GameElements/Seasons/Season7/Season_07.uasset",
        "FSD/Content/GameElements/Seasons/Season7/Season_07.uexp",
        "FSD/Content/Weapons/OSB_Test.uasset",
        "FSD/Content/Weapons/OC_Test.uexp",
        "FSD/Content/Localization/Game/en/Game.locres",
    ]
    ignored = ["FSD/Content/Weapons/Mesh.uasset", "FSD/Content/Weapons/OC_Test.png",
               "FSD/Content/Season_07_Challenge.uasset", "Engine/Content/OSB_Test.uasset"]
    assert catalog_entries("\n".join(wanted + ignored)) == sorted(wanted)


def test_extraction_rejects_paths_escaping_output():
    with pytest.raises(ValueError, match="Unsafe pak entry"):
        catalog_entries("FSD/Content/../../OC_Test.uasset")


def test_extraction_refuses_game_directory(tmp_path):
    pak = tmp_path / "game/FSD/Content/Paks/base.pak"
    pak.parent.mkdir(parents=True)
    pak.touch()
    with pytest.raises(ValueError, match="outside the game installation"):
        extract("repak", [pak], tmp_path / "game/extracted")
    assert not (tmp_path / "game/extracted").exists()


def test_catalog_missing_resources_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="FSD/Content"):
        build_catalog([tmp_path], {})


def test_catalog_does_not_drop_old_schematics(tmp_path):
    empty_locres(tmp_path)
    previous = {"Weapons": {"0123456789ABCDEF0123456789ABCDEF": {}}}
    with pytest.raises(ValueError, match="Existing schematics missing"):
        build_catalog([tmp_path], previous)


def test_locres_rejects_unsupported_version(tmp_path):
    path = empty_locres(tmp_path)
    data = bytearray(path.read_bytes())
    data[16] = 9
    path.write_bytes(data)
    with pytest.raises(ValueError, match="Unsupported localization version 9"):
        read_locres(path)
