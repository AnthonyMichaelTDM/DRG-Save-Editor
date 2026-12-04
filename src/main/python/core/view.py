from definitions import PROMO_RANKS
from helpers.overclock import Overclock
from helpers.enums import Category, Status
from helpers.datatypes import Item, OcData
from core.game_data import Localizer, resource_path

from PySide6.QtCore import QFile, QIODevice, Signal, Qt, QObject, QLocale, QSignalBlocker, QCollator
from PySide6.QtGui import QAction, QActionGroup, QFocusEvent
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import (QComboBox, QGroupBox, QLabel, QLineEdit,
                               QListWidget, QPushButton, QTreeWidget, QTreeWidgetItem,
                               QListWidgetItem, QFileDialog, QMainWindow)


_SORT_COLLATOR = QCollator()


class _SourceTreeItem(QTreeWidgetItem):
    def __lt__(self, other):
        column = self.treeWidget().sortColumn()
        source = self.data(column, Qt.ItemDataRole.UserRole + 1)
        other_source = other.data(column, Qt.ItemDataRole.UserRole + 1)
        return _SORT_COLLATOR.compare(
            source[2] if source else self.text(column),
            other_source[2] if other_source else other.text(column),
        ) < 0


class _SourceListItem(QListWidgetItem):
    def __lt__(self, other):
        return _SORT_COLLATOR.compare(
            self.data(Qt.ItemDataRole.UserRole + 2),
            other.data(Qt.ItemDataRole.UserRole + 2),
        ) < 0


class TextEditFocusChecking(QLineEdit):
    focus_out_signal = Signal(str, int)

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)

    def focusOutEvent(self, arg__1: QFocusEvent) -> None:
        # check for blank text
        box: str = self.objectName()
        if self.text() == "":
            return super().focusOutEvent(arg__1)

        value = int(self.text())
        self.focus_out_signal.emit(box, value)
        return super().focusOutEvent(arg__1)


# we use dependency injection to pass the widget to the EditorUI class
class EditorUI(QObject):
    language_changed = Signal(str)

    def __init__(self, language: str | None = None):
        super().__init__()
        if language is None:
            language = Localizer.language_for_locale(QLocale.system().name())
        self.localizer = Localizer(language)
        self.file_name = ""
        ui_file = QFile(str(resource_path("editor.ui")))
        if not ui_file.open(QIODevice.OpenModeFlag.ReadOnly):
            raise OSError(ui_file.errorString())

        # load the UI and do a basic check
        loader = QUiLoader()
        loader.registerCustomWidget(TextEditFocusChecking)
        widget = loader.load(ui_file, None)
        ui_file.close()
        if not isinstance(widget, QMainWindow):
            raise RuntimeError(loader.errorString() or "editor.ui root must be a QMainWindow")

        # set the inner widget to the loaded UI
        self.inner = widget

        # define the widget's custom attributes for type hinting

        self.actionOpen_Save_File: QAction = self.inner.actionOpen_Save_File  # type: ignore[attr-defined]
        self.actionReset_to_original_values: QAction = self.inner.actionReset_to_original_values  # type: ignore[attr-defined]
        self.actionSave_changes: QAction = self.inner.actionSave_changes  # type: ignore[attr-defined]
        self.actionAdd_overclock_crafting_materials: QAction = self.inner.actionAdd_overclock_crafting_materials  # type: ignore[attr-defined]
        self.actionSet_All_Classes_to_25: QAction = self.inner.actionSet_All_Classes_to_25  # type: ignore[attr-defined]
        self.actionMax_all_available_weapons: QAction = self.inner.actionMax_all_available_weapons  # type: ignore[attr-defined]

        self.bismor_text: QLabel = self.inner.__getattribute__("bismor_text")
        self.enor_text: QLabel = self.inner.__getattribute__("enor_text")
        self.jadiz_text: QLabel = self.inner.__getattribute__("jadiz_text")
        self.croppa_text: QLabel = self.inner.__getattribute__("croppa_text")
        self.magnite_text: QLabel = self.inner.__getattribute__("magnite_text")
        self.umanite_text: QLabel = self.inner.__getattribute__("umanite_text")

        self.barley_text: QLineEdit = self.inner.__getattribute__("barley_text")
        self.malt_text: QLineEdit = self.inner.__getattribute__("malt_text")
        self.starch_text: QLineEdit = self.inner.__getattribute__("starch_text")
        self.yeast_text: QLineEdit = self.inner.__getattribute__("yeast_text")

        self.error_text: QLineEdit = self.inner.__getattribute__("error_text")
        self.core_text: QLineEdit = self.inner.__getattribute__("core_text")
        self.credits_text: QLineEdit = self.inner.__getattribute__("credits_text")
        self.perk_text: QLineEdit = self.inner.__getattribute__("perk_text")
        self.data_text: QLineEdit = self.inner.__getattribute__("data_text")
        self.phazy_text: QLineEdit = self.inner.__getattribute__("phazy_text")

        self.classes_group: QGroupBox = self.inner.__getattribute__("classes_group")
        self.driller_xp: TextEditFocusChecking = self.inner.driller_xp  # type: ignore[attr-defined]
        self.driller_lvl_text: TextEditFocusChecking = self.inner.driller_lvl_text  # type: ignore[attr-defined]
        self.driller_xp_2: TextEditFocusChecking = self.inner.driller_xp_2  # type: ignore[attr-defined]
        self.driller_promo_box: QComboBox = self.inner.driller_promo_box  # type: ignore[attr-defined]
        self.engineer_xp: TextEditFocusChecking = self.inner.engineer_xp  # type: ignore[attr-defined]
        self.engineer_lvl_text: TextEditFocusChecking = self.inner.engineer_lvl_text  # type: ignore[attr-defined]
        self.engineer_xp_2: TextEditFocusChecking = self.inner.engineer_xp_2  # type: ignore[attr-defined]
        self.engineer_promo_box: QComboBox = self.inner.engineer_promo_box  # type: ignore[attr-defined]
        self.gunner_xp: TextEditFocusChecking = self.inner.__getattribute__("gunner_xp")
        self.gunner_lvl_text: TextEditFocusChecking = self.inner.gunner_lvl_text  # type: ignore[attr-defined]
        self.gunner_xp_2: TextEditFocusChecking = self.inner.gunner_xp_2  # type: ignore[attr-defined]
        self.gunner_promo_box: QComboBox = self.inner.gunner_promo_box  # type: ignore[attr-defined]
        self.scout_xp: TextEditFocusChecking = self.inner.__getattribute__("scout_xp")
        self.scout_lvl_text: TextEditFocusChecking = self.inner.scout_lvl_text  # type: ignore[attr-defined]
        self.scout_xp_2: TextEditFocusChecking = self.inner.scout_xp_2  # type: ignore[attr-defined]
        self.scout_promo_box: QComboBox = self.inner.__getattribute__("scout_promo_box")

        self.season_group: QGroupBox = self.inner.__getattribute__("season_group")
        self.season_xp: TextEditFocusChecking = self.inner.__getattribute__("season_xp")
        self.season_lvl_text: TextEditFocusChecking = self.inner.season_lvl_text  # type: ignore[attr-defined]
        self.scrip_text: QLineEdit = self.inner.__getattribute__("scrip_text")
        self.season_box: QComboBox = self.inner.__getattribute__("season_box")

        self.overclock_tree: QTreeWidget = self.inner.__getattribute__("overclock_tree")
        self.combo_oc_filter: QComboBox = self.inner.__getattribute__("combo_oc_filter")
        self.add_cores_button: QPushButton = self.inner.add_cores_button  # type: ignore[attr-defined]
        self.unforged_list: QListWidget = self.inner.__getattribute__("unforged_list")
        self.remove_selected_ocs: QPushButton = self.inner.remove_selected_ocs  # type: ignore[attr-defined]
        self.remove_all_ocs: QPushButton = self.inner.__getattribute__("remove_all_ocs")

        # set column names for overclock treeview
        self.overclock_tree.setHeaderLabels(["Overclock", "Status", "GUID"])

        # populate the promotion drop downs
        promo_boxes = [
            self.driller_promo_box,
            self.gunner_promo_box,
            self.engineer_promo_box,
            self.scout_promo_box,
        ]
        for i in promo_boxes:
            for j in PROMO_RANKS:
                i.addItem(j)
        self.overclock_tree.setColumnWidth(0, 300)
        self.overclock_tree.setColumnWidth(1, 90)
        self.unforged_list.setWordWrap(True)
        self.unforged_list.setTextElideMode(Qt.TextElideMode.ElideNone)
        for label in self.inner.findChildren(QLabel):
            if label.parentWidget().x() < 260 and label.objectName().endswith("_label"):
                label.setGeometry(8, label.y(), 122, label.height())

        for status in (None, Status.UNFORGED, Status.FORGED, Status.UNACQUIRED):
            self.combo_oc_filter.addItem(
                str(status) if status else "All", str(status) if status else None
            )

        self._captions = []
        for obj in [self.inner] + self.inner.findChildren(QObject):
            for prop in ("text", "title", "windowTitle", "toolTip", "statusTip", "whatsThis"):
                if prop == "text" and isinstance(obj, QLineEdit):
                    continue
                value = obj.property(prop)
                if isinstance(value, str) and value:
                    self._captions.append((obj, prop, value))

        self._caption_fonts = [
            (label, label.font()) for label in self.inner.findChildren(QLabel)
        ]
        self.language_menu = self.inner.menuBar().addMenu("")
        self.language_actions = QActionGroup(self.inner)
        for code, name in self.localizer.data["languages"].items():
            action = self.language_menu.addAction(name)
            action.setCheckable(True)
            action.setData(code)
            self.language_actions.addAction(action)
        self.language_actions.triggered.connect(lambda action: self.set_language(action.data()))
        self.set_language(language)

    def text(self, source: str) -> str:
        return self.localizer.text(source)

    @staticmethod
    def _fit_caption(label: QLabel) -> None:
        available = label.contentsRect().width()
        font = label.font()
        if available <= 0 or font.pointSizeF() <= 0:
            return
        for _ in range(8):
            if label.fontMetrics().horizontalAdvance(label.text()) <= available:
                break
            if font.pointSizeF() <= 6:
                break
            font.setPointSizeF(max(6, font.pointSizeF() - 0.5))
            label.setFont(font)

    def set_language(self, language: str) -> None:
        self.inner.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft if language == "ar"
            else Qt.LayoutDirection.LeftToRight
        )
        self.localizer.set_language(language)
        for label, font in self._caption_fonts:
            label.setFont(font)
        for obj, prop, source in self._captions:
            value = self.text(source)
            obj.setProperty(prop, value)
            if prop == "text" and isinstance(obj, QLabel):
                self._fit_caption(obj)
        self.language_menu.setTitle(self.text("Language"))
        for action in self.language_actions.actions():
            action.setChecked(action.data() == language)
        for combo in (self.driller_promo_box, self.gunner_promo_box,
                      self.engineer_promo_box, self.scout_promo_box):
            with QSignalBlocker(combo):
                for index, rank in enumerate(PROMO_RANKS):
                    combo.setItemText(index, self.localizer.promotion(rank))
        with QSignalBlocker(self.combo_oc_filter):
            for index in range(self.combo_oc_filter.count()):
                self.combo_oc_filter.setItemText(
                    index, self.text(self.combo_oc_filter.itemData(index) or "All")
                )
        with QSignalBlocker(self.season_box):
            for index in range(self.season_box.count()):
                self.season_box.setItemText(
                    index, self.localizer.season_name(self.season_box.itemData(index))
                )
        self.overclock_tree.setHeaderLabels([self.text("Overclock"), self.text("Status"), "GUID"])
        sorting = self.overclock_tree.isSortingEnabled()
        self.overclock_tree.setSortingEnabled(False)
        self._retranslate_tree(self.overclock_tree.invisibleRootItem())
        self.overclock_tree.setSortingEnabled(sorting)
        for index in range(self.unforged_list.count()):
            item = self.unforged_list.item(index)
            self._set_inventory_text(item, item.data(Qt.ItemDataRole.UserRole + 1))
        self.set_file_name(self.file_name)
        self.language_changed.emit(language)

    def set_file_name(self, path: str) -> None:
        self.file_name = path
        self.setWindowTitle(self.text("DRG Save Editor") + (f" - {path}" if path else ""))

    def _tree_text(self, item, column, source, kind="text", guid=""):
        item.setData(column, Qt.ItemDataRole.UserRole + 1, [kind, guid, str(source)])
        if kind == "item":
            value = self.localizer.item_name(guid, source)
        elif kind == "weapon":
            value = self.localizer.weapon_name(source)
        else:
            value = self.text(source)
        item.setText(column, value)

    def _retranslate_tree(self, parent):
        for index in range(parent.childCount()):
            item = parent.child(index)
            for column in (0, 1):
                source = item.data(column, Qt.ItemDataRole.UserRole + 1)
                if source:
                    kind, guid, text = source
                    self._tree_text(item, column, text, kind, guid)
            self._retranslate_tree(item)

    def refresh_oc_statuses(self, guid_dict):
        def visit(parent):
            for index in range(parent.childCount()):
                item = parent.child(index)
                guid = item.text(2)
                if guid in guid_dict:
                    status = str(guid_dict[guid].status)
                    item.setData(1, Qt.ItemDataRole.UserRole, status)
                    self._tree_text(item, 1, status)
                visit(item)
        sorting = self.overclock_tree.isSortingEnabled()
        self.overclock_tree.setSortingEnabled(False)
        visit(self.overclock_tree.invisibleRootItem())
        self.overclock_tree.setSortingEnabled(sorting)
        self.filter_overclocks()

    def show(self):
        self.inner.show()

    def setWindowTitle(self, title: str) -> None:
        self.inner.setWindowTitle(title)

    def show_empty_oc_tree(self):
        overclock_tree = self.overclock_tree.invisibleRootItem()
        error_text = _SourceTreeItem(overclock_tree)
        self._tree_text(error_text, 0, "No dwarf promoted yet")
        self.add_cores_button.setEnabled(False)

    def build_oc_tree(self, oc_data: OcData, guid_dict: dict[str, Item]) -> None:
        overclock_tree = self.overclock_tree.invisibleRootItem()

        self.make_weapon_oc_tree(overclock_tree, oc_data, guid_dict)
        self.make_non_weapon_oc_trees(overclock_tree, oc_data, guid_dict)

        self.overclock_tree.sortItems(0, Qt.SortOrder.AscendingOrder)
        self.add_cores_button.setEnabled(True)

    def make_non_weapon_oc_trees(
        self, tree: QTreeWidgetItem, oc_data: OcData, guid_dict: dict[str, Item]
    ):
        for category, data in oc_data.non_weapon.items():
            non_weapon_category = _SourceTreeItem(tree)
            self._tree_text(non_weapon_category, 0, category)
            for oc_name, dwarves in data.items():
                char_entry = _SourceTreeItem(non_weapon_category)
                self._tree_text(char_entry, 0, oc_name, "item", next(iter(dwarves.values())))
                for dwarf, uuid in dwarves.items():
                    oc_entry = _SourceTreeItem(char_entry)
                    self._tree_text(oc_entry, 0, dwarf)
                    self._tree_text(oc_entry, 1, guid_dict[uuid].status)
                    oc_entry.setData(1, Qt.ItemDataRole.UserRole, str(guid_dict[uuid].status))
                    oc_entry.setText(2, uuid)

    def make_weapon_oc_tree(
        self, tree: QTreeWidgetItem, oc_data: OcData, guid_dict: dict[str, Item]
    ):
        weapon_category_entry = _SourceTreeItem(tree)
        self._tree_text(weapon_category_entry, 0, Category.WEAPONS)
        for char, weapons in oc_data.weapon.items():
            char_entry = _SourceTreeItem(weapon_category_entry)
            self._tree_text(char_entry, 0, char)
            for weapon, oc_names in weapons.items():
                weapon_entry = _SourceTreeItem(char_entry)
                self._tree_text(weapon_entry, 0, weapon, "weapon")
                for name, uuid in oc_names.items():
                    oc_entry = _SourceTreeItem(weapon_entry)
                    self._tree_text(oc_entry, 0, name, "item", uuid)
                    self._tree_text(oc_entry, 1, guid_dict[uuid].status)
                    oc_entry.setData(1, Qt.ItemDataRole.UserRole, str(guid_dict[uuid].status))
                    oc_entry.setText(2, uuid)

    def populate_unforged_list(self, unforged: list[Overclock]) -> None:
        # populates the list on acquired but unforged overclocks (includes cosmetics)
        self.unforged_list.clear()
        for oc_item in unforged:
            self.add_inventory_item(oc_item)

    def add_inventory_item(self, oc_item: Overclock) -> None:
        item = _SourceListItem()
        if oc_item.category == Category.WEAPONS:
            source = f"{oc_item.weapon}: {oc_item.name} ({oc_item.guid})"
        elif oc_item.name:
            source = f"Cosmetic: {oc_item.name} - {oc_item.dwarf} ({oc_item.guid})"
        else:
            source = f"Unknown: ({oc_item.guid})"
        item.setData(Qt.ItemDataRole.UserRole + 2, source)
        item.setData(Qt.ItemDataRole.UserRole, oc_item.guid)
        item.setData(Qt.ItemDataRole.UserRole + 1, oc_item)
        self._set_inventory_text(item, oc_item)
        self.unforged_list.addItem(item)

    def _set_inventory_text(self, item, oc_item):
        name = self.localizer.item_name(oc_item.guid, oc_item.name)
        if oc_item.category == Category.WEAPONS:
            text = f"{self.localizer.weapon_name(oc_item.weapon)}: {name}"
        elif oc_item.name:
            text = f"{self.text('Cosmetic')}: {name} - {self.text(oc_item.dwarf)}"
        else:
            text = self.text("Unknown")
        item.setText(text)
        item.setToolTip(f"{text}\n{oc_item.guid}")

    def get_file_name(self, steam_path: str):
        return QFileDialog.getOpenFileName(
            self.inner,
            self.text("Open Save File..."),
            steam_path,
            self.text("Player Save Files (*.sav);;All Files (*.*)"),
        )[0]

    def filter_overclocks(self) -> None:
        item_filter = self.combo_oc_filter.currentData()
        tree_root = self.overclock_tree.invisibleRootItem()
        self._traverse_overclock_tree(tree_root, item_filter)

    def _traverse_overclock_tree(self, node: QTreeWidgetItem, item_filter: str | None):
        for i in range(node.childCount()):
            child = node.child(i)
            status = child.data(1, Qt.ItemDataRole.UserRole)
            if status is None:
                self._traverse_overclock_tree(child, item_filter)
                if child.childCount():
                    child.setHidden(all(child.child(j).isHidden() for j in range(child.childCount())))
            else:
                child.setHidden(item_filter is not None and status != item_filter)
