from pathlib import Path
import struct

import pytest
from PySide6.QtCore import Qt

from core.controller import Controller
from core.localization import Localizer
from core.view import EditorUI
from helpers.enums import Status

from core.file_parser import Parser
from core.file_writer import make_save_file, write_season_data
from core.season import season_positions
from core.state_manager import Stats
from definitions import SEASON_GUIDS


SEASON7 = "FFBB9B9722B47B46B3E678CB06EBE1EC"
TRICK_SHOT = "150E6FF53A8AD3478D90928744B3C5EB"


def with_season7(save_data):
    # The repository fixtures predate S7. Replace a known season identifier;
    # this exercises the real single/multi-season serialization, not a live S7 save.
    return save_data.replace(bytes.fromhex(SEASON_GUIDS[5]), bytes.fromhex(SEASON7))


@pytest.mark.parametrize("filename,season", [
    ("sample.sav", 5),
    ("sample_issue97.sav", 4),
    ("sample_missing_all_but_one_season.sav", 1),
])
def test_season7_writes_only_tagged_values(filename, season):
    original = (Path("tests") / filename).read_bytes().replace(
        bytes.fromhex(SEASON_GUIDS[season]), bytes.fromhex(SEASON7))
    state = Stats()
    state.season_data = Parser.get_season_data(original)
    state.season_data[7] = {"xp": 123456, "scrip": 42}
    xp, scrip = season_positions(original, SEASON7)
    expected = bytearray(original)
    struct.pack_into("<i", expected, xp, 123456)
    struct.pack_into("<i", expected, scrip, 42)
    output = write_season_data(state, original)
    assert output == bytes(expected)
    assert Parser.get_one_season_data(output, SEASON7) == {"xp": 123456, "scrip": 42}


def test_malformed_season_does_not_write_arbitrary_offsets(save_data):
    original = with_season7(save_data)
    xp, _ = season_positions(original, SEASON7)
    malformed = original[:xp - 28] + b"ZZ" + original[xp - 26:]
    state = Stats()
    state.season_data = {7: {"xp": 1, "scrip": 1}}
    with pytest.raises(ValueError, match="missing XP"):
        Parser.get_one_season_data(malformed, SEASON7)
    with pytest.raises(ValueError, match="missing XP"):
        write_season_data(state, malformed)


def find_core(widget, guid):
    matches = widget.overclock_tree.findItems(
        guid, Qt.MatchFlag.MatchExactly | Qt.MatchFlag.MatchRecursive, 2)
    assert len(matches) == 1
    return matches[0]


def language_action(widget, language):
    return next(action for action in widget.language_actions.actions()
                if action.data() == language)


def test_language_switch_preserves_edits_identity_and_filter(qtbot, save_data, tmp_path):
    widget = EditorUI(language="en")
    qtbot.addWidget(widget.inner)
    controller = Controller(widget, Stats())
    original = with_season7(save_data)
    controller.setup(original)
    widget.credits_text.setText("98765")
    widget.season_lvl_text.setText("25")
    widget.season_xp.setText("4321")
    widget.scrip_text.setText("17")
    widget.combo_oc_filter.setCurrentIndex(widget.combo_oc_filter.findData(str(Status.UNACQUIRED)))
    core = find_core(widget, TRICK_SHOT)
    widget.overclock_tree.setCurrentItem(core)
    core.setExpanded(True)
    language_action(widget, "zh-CN").trigger()
    assert widget.inner.bismor_label.text() == "蜂母石"
    assert core.text(0) == "花式射击"
    assert widget.season_box.currentText() == "7 · 应急预案"
    assert widget.overclock_tree.currentItem() is core
    assert core.isExpanded()
    assert widget.credits_text.text() == "98765"
    assert widget.season_xp.text() == "4321"
    assert widget.season_lvl_text.text() == "25"
    assert widget.scrip_text.text() == "17"
    assert widget.combo_oc_filter.currentData() == str(Status.UNACQUIRED)
    widget.add_cores_button.click()
    assert core.isHidden()
    assert controller.state_manager.guid_dict[TRICK_SHOT].status == Status.UNFORGED
    inventory_item = next(widget.unforged_list.item(i) for i in range(widget.unforged_list.count())
                          if widget.unforged_list.item(i).data(Qt.ItemDataRole.UserRole) == TRICK_SHOT)
    assert "花式射击" in inventory_item.text()
    widget.unforged_list.setCurrentItem(inventory_item)
    widget.remove_selected_ocs.click()
    assert not core.isHidden()
    assert controller.state_manager.guid_dict[TRICK_SHOT].status == Status.UNACQUIRED
    widget.add_cores_button.click()
    assert core.isHidden()
    language_action(widget, "zh-TW").trigger()
    assert core.text(0) == "彈射彈"
    assert widget.inner.drill_class_label.text() == "鑽頭工"
    assert widget.combo_oc_filter.currentData() == str(Status.UNACQUIRED)
    assert widget.season_xp.text() == "4321"
    controller.file_name = str(tmp_path / "edited.sav")
    Path(controller.file_name).write_bytes(original)
    widget.actionSave_changes.trigger()
    reread = Stats()
    reread.parse_data(Path(controller.file_name).read_bytes())
    assert reread.credits == 98765
    assert reread.season_data[7] == {"xp": 129321, "scrip": 17}
    assert reread.guid_dict[TRICK_SHOT].status == Status.UNFORGED
    language_action(widget, "en").trigger()
    assert core.text(0) == "Trick Shot"
    assert widget.season_xp.text() == "4321"


def test_missing_seasons_disable_then_reenable_without_cross_save_leak(qtbot, save_data):
    empty = save_data
    for guid in SEASON_GUIDS.values():
        empty = empty.replace(bytes.fromhex(guid), bytes(16))
    widget = EditorUI(language="zh-CN")
    qtbot.addWidget(widget.inner)
    controller = Controller(widget, Stats())
    controller.setup(empty)
    assert not widget.season_group.isEnabled()
    assert widget.season_box.count() == 0
    language_action(widget, "zh-TW").trigger()
    controller.setup(with_season7(save_data))
    assert widget.season_group.isEnabled()
    assert widget.season_box.currentData() == 7
    widget.season_xp.setText("4000")
    controller.setup(save_data)
    assert controller.season_selected == 5
    assert widget.season_xp.text() == "3581"
    assert 7 not in controller.state_manager.season_data


def test_official_cosmetic_names_and_unknown_guid_survive_roundtrip(save_data):
    localizer = Localizer("zh-CN")
    skin = "32DD081B9019954B96CEBEC0FB6DA0AC"
    assert localizer.item_name(skin, "") == "热辣火焰"
    localizer.set_language("zh-TW")
    assert localizer.item_name(skin, "") == "熾熱火焰"
    assert localizer.item_name("UNKNOWN", "Unmapped item") == "Unmapped item"
    original = with_season7(save_data)
    state = Stats()
    state.parse_data(original)
    known = state.get_unforged_overclocks()[0].guid
    unknown = "0123456789ABCDEF0123456789ABCDEF"
    original = original.replace(bytes.fromhex(known), bytes.fromhex(unknown))
    state.parse_data(original)
    assert any(oc.guid == unknown for oc in state.get_unforged_overclocks())
    assert make_save_file(original, state) == original


def test_bundled_resources_work_outside_project_directory(qtbot, monkeypatch, tmp_path, save_data):
    monkeypatch.chdir(tmp_path)
    widget = EditorUI(language="zh-CN")
    qtbot.addWidget(widget.inner)
    controller = Controller(widget, Stats())
    controller.setup(save_data)
    assert find_core(widget, TRICK_SHOT).text(0) == "花式射击"


def tree_identity_order(parent):
    return tuple((parent.child(i).text(2), tree_identity_order(parent.child(i)))
                 for i in range(parent.childCount()))


@pytest.mark.parametrize("initial_language", ["en", "zh-CN", "zh-TW"])
def test_language_preserves_english_order_and_filter_positions(qtbot, save_data, initial_language):
    reference = EditorUI(language="en")
    qtbot.addWidget(reference.inner)
    reference_controller = Controller(reference, Stats())
    reference_controller.setup(save_data)
    widget = EditorUI(language=initial_language)
    qtbot.addWidget(widget.inner)
    controller = Controller(widget, Stats())
    controller.setup(save_data)
    core = find_core(widget, TRICK_SHOT)
    widget.overclock_tree.setCurrentItem(core)
    core.parent().setExpanded(True)

    for column in (0, 1, 2):
        for order in (Qt.SortOrder.AscendingOrder, Qt.SortOrder.DescendingOrder):
            reference.overclock_tree.sortItems(column, order)
            expected = tree_identity_order(reference.overclock_tree.invisibleRootItem())
            widget.overclock_tree.sortItems(column, order)
            assert tree_identity_order(widget.overclock_tree.invisibleRootItem()) == expected
            for language in ("zh-CN", "zh-TW", "en"):
                language_action(widget, language).trigger()
                assert tree_identity_order(widget.overclock_tree.invisibleRootItem()) == expected
                assert widget.overclock_tree.currentItem() is core
                assert core.parent().isExpanded()
                assert [widget.combo_oc_filter.itemData(i) for i in range(4)] == [
                    None, str(Status.UNFORGED), str(Status.FORGED), str(Status.UNACQUIRED),
                ]

    # Adding a core sorts the inventory; its position must not depend on language.
    reference.overclock_tree.setCurrentItem(find_core(reference, TRICK_SHOT))
    reference.add_cores_button.click()
    expected_inventory = [reference.unforged_list.item(i).data(Qt.ItemDataRole.UserRole)
                          for i in range(reference.unforged_list.count())]
    for language in ("zh-CN", "zh-TW", "en"):
        language_action(widget, language).trigger()
        widget.add_cores_button.click()
        assert [widget.unforged_list.item(i).data(Qt.ItemDataRole.UserRole)
                for i in range(widget.unforged_list.count())] == expected_inventory
        item = next(widget.unforged_list.item(i) for i in range(widget.unforged_list.count())
                    if widget.unforged_list.item(i).data(Qt.ItemDataRole.UserRole) == TRICK_SHOT)
        widget.unforged_list.setCurrentItem(item)
        widget.remove_selected_ocs.click()
