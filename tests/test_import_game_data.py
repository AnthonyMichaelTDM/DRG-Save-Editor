import pytest

from tools.import_game_data import resolve_name_key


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
