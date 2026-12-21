"""Reusable Fluent Widgets building blocks for the Apotheosis launcher."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    BodyLabel,
    CaptionLabel,
    ComboBox,
    DoubleSpinBox,
    EditableComboBox,
    IconWidget,
    LineEdit,
    PushButton,
    SimpleCardWidget,
    SmoothScrollArea,
    SpinBox,
    StrongBodyLabel,
    SwitchButton,
    setFont,
)
from qfluentwidgets.common.style_sheet import isDarkTheme

from .core import PROJECT_ROOT, resolve_path

ACCENT = "#D6A24A"


class ThemedCard(SimpleCardWidget):
    """A slightly more opaque card so content stays readable on the Spire scene."""

    def _normalBackgroundColor(self) -> QColor:
        # Dark: blue-black stone with a trace of the backdrop showing through.
        # Light: warm parchment rather than a clinical white.
        return QColor(13, 23, 33, 222) if isDarkTheme() else QColor(251, 247, 239, 228)

    def _hoverBackgroundColor(self) -> QColor:
        return self._normalBackgroundColor()

    def _pressedBackgroundColor(self) -> QColor:
        return self._normalBackgroundColor()

    def _disabledBackgroundColor(self) -> QColor:
        return self._normalBackgroundColor()

    def _focusInBackgroundColor(self) -> QColor:
        return self._normalBackgroundColor()


def make_line(placeholder: str = "", width: int | None = None) -> LineEdit:
    widget = LineEdit()
    widget.setPlaceholderText(placeholder)
    widget.setClearButtonEnabled(True)
    if width:
        widget.setMinimumWidth(width)
    return widget


def make_combo(options: Sequence[tuple[str, str]], width: int | None = None) -> ComboBox:
    combo = ComboBox()
    for label, value in options:
        combo.addItem(label, userData=value)
    if width:
        combo.setMinimumWidth(width)
    return combo


def make_switch() -> SwitchButton:
    return SwitchButton()


def set_combo_data(combo: ComboBox, value: Any) -> None:
    for index in range(combo.count()):
        if combo.itemData(index) == value:
            combo.setCurrentIndex(index)
            return
    combo.setCurrentIndex(0)


class Separator(QFrame):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedHeight(1)
        self.setStyleSheet("QFrame { background-color: rgba(127, 127, 127, 0.16); border: none; }")


class FormRow(QWidget):
    """A title + caption on the left and a control on the right."""

    def __init__(self, title: str, description: str, control: QWidget | None = None,
                 parent: QWidget | None = None, grow: bool = False):
        super().__init__(parent)
        self.hBoxLayout = QHBoxLayout(self)
        self.hBoxLayout.setContentsMargins(0, 12, 0, 12)
        self.hBoxLayout.setSpacing(18)

        self.textLayout = QVBoxLayout()
        self.textLayout.setSpacing(2)
        self.titleLabel = BodyLabel(title, self)
        setFont(self.titleLabel, 14, QFont.Weight.Medium)
        self.textLayout.addWidget(self.titleLabel)
        self.descriptionLabel: CaptionLabel | None = None
        if description:
            self.descriptionLabel = CaptionLabel(description, self)
            setFont(self.descriptionLabel, 12)
            self.descriptionLabel.setWordWrap(True)
            self.textLayout.addWidget(self.descriptionLabel)
        self.hBoxLayout.addLayout(self.textLayout, 1)
        self.control = control
        if control is not None:
            control.setParent(self)
            self.hBoxLayout.addWidget(
                control,
                1 if grow else 0,
                Qt.AlignmentFlag.AlignVCenter,
            )


class SectionCard(ThemedCard):
    """A rounded Fluent card with a header and a vertical list of form rows."""

    def __init__(self, title: str, subtitle: str = "", icon=None,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.setBorderRadius(12)
        self._rows = 0
        self.rootLayout = QVBoxLayout(self)
        self.rootLayout.setContentsMargins(22, 16, 22, 16)
        self.rootLayout.setSpacing(0)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 8)
        header.setSpacing(10)
        if icon is not None:
            icon_widget = IconWidget(icon, self)
            icon_widget.setFixedSize(20, 20)
            header.addWidget(icon_widget, 0, Qt.AlignmentFlag.AlignVCenter)
        text_box = QVBoxLayout()
        text_box.setSpacing(1)
        self.titleLabel = StrongBodyLabel(title, self)
        setFont(self.titleLabel, 16, QFont.Weight.DemiBold)
        text_box.addWidget(self.titleLabel)
        if subtitle:
            self.subtitleLabel = CaptionLabel(subtitle, self)
            setFont(self.subtitleLabel, 12)
            self.subtitleLabel.setWordWrap(True)
            text_box.addWidget(self.subtitleLabel)
        header.addLayout(text_box, 1)
        self.rootLayout.addLayout(header)

        self.body = QVBoxLayout()
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(0)
        self.rootLayout.addLayout(self.body)

    def add_row(self, title: str, description: str, control: QWidget | None = None,
                grow: bool = False) -> FormRow:
        if self._rows:
            self.body.addWidget(Separator(self))
        row = FormRow(title, description, control, self, grow)
        self.body.addWidget(row)
        self._rows += 1
        return row

    def add_custom(self, widget: QWidget, top: int = 4, bottom: int = 0) -> None:
        if self._rows:
            self.body.addWidget(Separator(self))
            self._rows += 1
        if top or bottom:
            wrapper = QWidget(self)
            lay = QVBoxLayout(wrapper)
            lay.setContentsMargins(0, top, 0, bottom)
            lay.addWidget(widget)
            self.body.addWidget(wrapper)
        else:
            self.body.addWidget(widget)


class PathField(QWidget):
    """A Fluent LineEdit with a native Windows file/folder picker button."""

    def __init__(self, kind: str = "file", filters: str = "", placeholder: str = "",
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.kind = kind
        self.filters = filters or "所有文件 (*)"
        self.start_dir: str | None = None
        self.hBoxLayout = QHBoxLayout(self)
        self.hBoxLayout.setContentsMargins(0, 0, 0, 0)
        self.hBoxLayout.setSpacing(8)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.edit = LineEdit(self)
        self.edit.setClearButtonEnabled(True)
        self.edit.setPlaceholderText(placeholder)
        self.edit.textChanged.connect(lambda text: self.edit.setToolTip(text))
        self.button = PushButton("浏览", self)
        self.button.setFixedWidth(64)
        self.button.setFixedHeight(32)
        self.button.clicked.connect(self._browse)
        self.hBoxLayout.addWidget(self.edit, 1)
        self.hBoxLayout.addWidget(self.button, 0)

    def text(self) -> str:
        return self.edit.text()

    def setText(self, text: str) -> None:
        self.edit.setText(str(text))
        # Long absolute paths should show their drive/root, not just the tail.
        self.edit.setCursorPosition(0)

    def setPlaceholderText(self, text: str) -> None:
        self.edit.setPlaceholderText(text)

    def setReadOnly(self, readonly: bool = True) -> None:
        self.edit.setReadOnly(readonly)

    def hide_button(self) -> None:
        self.button.hide()

    def _browse(self) -> None:
        text = self.edit.text().strip()
        if text:
            start = resolve_path(text, PROJECT_ROOT)
            start = start if start.is_dir() else start.parent
        elif self.start_dir:
            start = Path(self.start_dir)
        else:
            start = PROJECT_ROOT
        try:
            start_text = str(start if start.is_dir() else PROJECT_ROOT)
        except OSError:
            start_text = str(PROJECT_ROOT)

        if self.kind == "folder":
            selected = QFileDialog.getExistingDirectory(self, "选择文件夹", start_text)
        elif self.kind == "save":
            selected, _ = QFileDialog.getSaveFileName(self, "选择文件", start_text, self.filters)
        else:
            selected, _ = QFileDialog.getOpenFileName(self, "选择文件", start_text, self.filters)
        if selected:
            self.setText(str(Path(selected)))


class BasePage(QWidget):
    """A scrollable Fluent page with generic state bindings."""

    def __init__(self, ctl, title: str, subtitle: str, parent: QWidget | None = None):
        super().__init__(parent=parent)
        self.ctl = ctl
        self._lines: dict[str, Any] = {}
        self._combos: dict[str, ComboBox] = {}
        self._editables: dict[str, EditableComboBox] = {}
        self._ints: dict[str, SpinBox] = {}
        self._floats: dict[str, DoubleSpinBox] = {}
        self._switches: dict[str, SwitchButton] = {}

        self.outerLayout = QVBoxLayout(self)
        self.outerLayout.setContentsMargins(28, 8, 28, 10)
        self.outerLayout.setSpacing(10)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 4)
        header.setSpacing(12)
        accent_bar = QFrame(self)
        accent_bar.setFixedSize(4, 30)
        accent_bar.setStyleSheet(
            f"QFrame {{ background-color: {ACCENT}; border-radius: 2px; border: none; }}"
        )
        header.addWidget(accent_bar, 0, Qt.AlignmentFlag.AlignVCenter)
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        self.titleLabel = StrongBodyLabel(title, self)
        setFont(self.titleLabel, 25, QFont.Weight.DemiBold)
        self.subtitleLabel = CaptionLabel(subtitle, self)
        setFont(self.subtitleLabel, 12)
        self.subtitleLabel.setWordWrap(True)
        title_box.addWidget(self.titleLabel)
        title_box.addWidget(self.subtitleLabel)
        header.addLayout(title_box, 1)
        self.outerLayout.addLayout(header)

        self.scrollArea = SmoothScrollArea(self)
        self.scrollArea.setWidgetResizable(True)
        self.scrollArea.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scrollArea.setStyleSheet("SmoothScrollArea { background: transparent; border: none; }")
        self.scrollArea.viewport().setStyleSheet("background: transparent;")
        self.content = QWidget(self.scrollArea)
        self.content.setObjectName("pageContent")
        self.content.setStyleSheet("#pageContent { background: transparent; }")
        self.body = QVBoxLayout(self.content)
        self.body.setContentsMargins(0, 6, 12, 22)
        self.body.setSpacing(14)
        self.scrollArea.setWidget(self.content)
        self.outerLayout.addWidget(self.scrollArea, 1)

    # -- generic state binding helpers ------------------------------------
    def bind_line(self, key: str, widget: Any) -> None:
        self._lines[key] = widget

    def bind_combo(self, key: str, widget: ComboBox) -> None:
        self._combos[key] = widget

    def bind_editable(self, key: str, widget: EditableComboBox) -> None:
        self._editables[key] = widget

    def bind_int(self, key: str, widget: SpinBox) -> None:
        self._ints[key] = widget

    def bind_float(self, key: str, widget: DoubleSpinBox) -> None:
        self._floats[key] = widget

    def bind_switch(self, key: str, widget: SwitchButton) -> None:
        self._switches[key] = widget

    def load_fields(self, state: dict[str, Any]) -> None:
        for key, widget in self._lines.items():
            widget.setText(str(state.get(key, "")))
        for key, widget in self._combos.items():
            set_combo_data(widget, state.get(key))
        for key, widget in self._editables.items():
            text = str(state.get(key, ""))
            # EditableComboBox.currentText() is the line-edit text.  Its
            # setCurrentText() only accepts values already in the drop-down,
            # so custom --search expressions must use setText().
            if widget.findText(text) >= 0:
                widget.setCurrentText(text)
            else:
                widget.setText(text)
        for key, widget in self._ints.items():
            try:
                widget.setValue(int(state.get(key, 0)))
            except (TypeError, ValueError):
                widget.setValue(widget.minimum())
        for key, widget in self._floats.items():
            try:
                widget.setValue(float(state.get(key, 0)))
            except (TypeError, ValueError):
                widget.setValue(widget.minimum())
        for key, widget in self._switches.items():
            widget.setChecked(bool(state.get(key, False)))

    def read_fields(self, state: dict[str, Any]) -> None:
        for key, widget in self._lines.items():
            state[key] = widget.text().strip()
        for key, widget in self._combos.items():
            state[key] = widget.currentData()
        for key, widget in self._editables.items():
            state[key] = widget.currentText().strip()
        for key, widget in self._ints.items():
            state[key] = int(widget.value())
        for key, widget in self._floats.items():
            state[key] = float(widget.value())
        for key, widget in self._switches.items():
            state[key] = bool(widget.isChecked())

    def update_dynamic(self, state: dict[str, Any], plan) -> None:
        """Subclasses update derived labels / disabled states here."""


def add_line_grid(card: SectionCard, definitions: Sequence[tuple[str, str, str]],
                  columns: int = 3) -> dict[str, LineEdit]:
    """Add compact labelled LineEdit cells to a card and return key -> edit.

    definitions: (state_key, label, placeholder)
    """

    widget = QWidget(card)
    grid = QGridLayout(widget)
    grid.setContentsMargins(0, 12, 0, 4)
    grid.setHorizontalSpacing(18)
    grid.setVerticalSpacing(10)
    edits: dict[str, LineEdit] = {}
    for index, (key, label, placeholder) in enumerate(definitions):
        column = index % columns
        row = index // columns
        label_widget = CaptionLabel(label, widget)
        setFont(label_widget, 12)
        edit = LineEdit(widget)
        edit.setPlaceholderText(placeholder)
        edit.setClearButtonEnabled(True)
        if placeholder:
            edit.setToolTip(placeholder)
        grid.addWidget(label_widget, row * 2, column)
        grid.addWidget(edit, row * 2 + 1, column)
        edits[key] = edit
    grid.setColumnStretch(columns - 1, 1)
    for column in range(columns):
        grid.setColumnStretch(column, 1)
    if card._rows:
        card.body.addWidget(Separator(card))
        card._rows += 1
    card.body.addWidget(widget)
    return edits
