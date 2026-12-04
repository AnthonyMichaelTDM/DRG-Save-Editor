import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from core.controller import Controller
from core.game_data import Localizer
from core.state_manager import Stats
from core.view import EditorUI


TRICK_SHOT = "150E6FF53A8AD3478D90928744B3C5EB"
FLAMING_HOT = "32DD081B9019954B96CEBEC0FB6DA0AC"
GAME_NAMES = {
    "en": ("Trick Shot", "Flaming Hot"),
    "zh-CN": ("花式射击", "热辣火焰"),
    "zh-TW": ("彈射彈", "熾熱火焰"),
    "ar": ("Trick Shot", "Flaming Hot"),
    "de": ("Trick Shot", "Lodernd heiß"),
    "es-419": ("Tiro de Habilidad", "Flameante"),
    "es-ES": ("Trick Shot", "Incandescente"),
    "fr": ("Trickshot", "Flamme incandescante"),
    "it": ("Carambola", "Fiammeggiante"),
    "ja": ("トリック ショット", "灼熱"),
    "ko": ("트릭샷", "뜨겁게 불타오름"),
    "nl": ("Trick Shot", "Flaming Hot"),
    "pl": ("Strzelec Popisowy", "Wrząco Gorący"),
    "pt-BR": ("Tiro de Habilidade", "Flamejante"),
    "ru": ("Трюк-выстрел", "Пламенно-горячий"),
    "tr": ("Trick Shot", "Cayır Cayır"),
    "uk": ("Trick Shot", "Пекучий вогник"),
}


def find_item(widget, guid):
    matches = widget.overclock_tree.findItems(
        guid, Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchRecursive, 2
    )
    assert len(matches) == 1
    return matches[0]


def tree_identity_order(parent):
    return tuple((parent.child(i).text(2), tree_identity_order(parent.child(i)))
                 for i in range(parent.childCount()))


def test_supported_locales_render_official_names_and_preserve_ui_state(qtbot, save_data):
    widget = EditorUI(language="en")
    qtbot.addWidget(widget.inner)
    controller = Controller(widget, Stats())
    controller.setup(save_data)
    widget.credits_text.setText("98765")
    core = find_item(widget, TRICK_SHOT)
    widget.overclock_tree.setCurrentItem(core)
    expected_tree_order = tree_identity_order(widget.overclock_tree.invisibleRootItem())
    expected_inventory_order = tuple(
        widget.unforged_list.item(i).data(Qt.ItemDataRole.UserRole)
        for i in range(widget.unforged_list.count())
    )
    skin = Localizer("en").item_name(FLAMING_HOT, "")
    assert skin == "Flaming Hot"

    for language, (overclock_name, skin_name) in GAME_NAMES.items():
        action = next(action for action in widget.language_actions.actions()
                      if action.data() == language)
        action.trigger()
        assert tree_identity_order(widget.overclock_tree.invisibleRootItem()) == expected_tree_order
        assert tuple(widget.unforged_list.item(i).data(Qt.ItemDataRole.UserRole)
                     for i in range(widget.unforged_list.count())) == expected_inventory_order
        assert core.text(0) == overclock_name
        assert widget.localizer.item_name(FLAMING_HOT, "") == skin_name
        assert widget.actionSave_changes.text() == (
            widget.localizer.data["editor_translations"][language]["Save changes"]
        )
        assert widget.overclock_tree.currentItem() is core
        assert widget.credits_text.text() == "98765"
        expected_direction = (
            Qt.LayoutDirection.RightToLeft if language == "ar"
            else Qt.LayoutDirection.LeftToRight
        )
        assert widget.inner.layoutDirection() == expected_direction
        for label in widget.inner.findChildren(QLabel):
            if label.text() and label.width() > 0:
                assert label.fontMetrics().horizontalAdvance(label.text()) <= (
                    label.contentsRect().width()
                )


def test_locale_bundle_keeps_editor_labels_complete_and_tracks_official_fallbacks():
    localizer = Localizer("en")
    assert set(localizer.data["languages"]) == set(GAME_NAMES)
    english_labels = set(localizer.data["editor_translations"]["en"])
    for language in GAME_NAMES:
        assert set(localizer.data["editor_translations"][language]) == english_labels
        coverage = localizer.data["locale_source"]["translation_coverage"][language]
        assert coverage["translated"] + coverage["missing"] == coverage["required"]
    assert localizer.data["locale_source"]["translation_coverage"]["ko"]["missing"] == 0
    assert localizer.data["locale_source"]["translation_coverage"]["ar"]["missing"] > 0

    arabic = Localizer("ar")
    assert arabic.item_name("041C5654EDE9584DA5D9F90FD78E5A00", "fallback") == "Mighty Pelt"
    assert Localizer("zh-TW").text("Status") == "狀態"
    assert Localizer("zh-TW").text("Legendary") == "傳奇"


@pytest.mark.parametrize(("locale", "language"), [
    ("de_DE", "de"),
    ("es_ES", "es-ES"),
    ("pt_BR", "pt-BR"),
    ("zh_HK", "zh-TW"),
    ("ru_RU", "ru"),
    ("unknown_QQ", "en"),
])
def test_system_locale_selects_supported_language(locale, language):
    assert Localizer.language_for_locale(locale) == language
