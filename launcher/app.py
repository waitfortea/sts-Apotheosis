"""Apotheosis 启动器 — a Fluent (qfluentwidgets) launcher for the real game.

The UI only builds commands; all parsing/validation lives in ``core.py`` and
ends up in the real ``sts_bridge.play`` entry point of this project.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QProcess, QProcessEnvironment, QSize, Qt, QTimer, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QFont, QIcon, QPainter, QTextCursor
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QSizePolicy,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    BodyLabel,
    CaptionLabel,
    ComboBox,
    DoubleSpinBox,
    EditableComboBox,
    FluentIcon as FIF,
    FluentWindow,
    IndeterminateProgressBar,
    InfoBar,
    InfoBarPosition,
    MessageBox,
    NavigationItemPosition,
    PrimaryPushButton,
    PushButton,
    SimpleCardWidget,
    Slider,
    SmoothScrollArea,
    SpinBox,
    StrongBodyLabel,
    SwitchButton,
    TableWidget,
    TextEdit,
    Theme,
    TransparentPushButton,
    setFont,
    setTheme,
    setThemeColor,
)
from qfluentwidgets.common.style_sheet import isDarkTheme

from . import art, core
from .widgets import (
    ACCENT,
    BasePage,
    FormRow,
    PathField,
    SectionCard,
    Separator,
    ThemedCard,
    add_line_grid,
    make_combo,
    make_line,
    make_switch,
    set_combo_data,
)

PROJECT_ROOT = core.PROJECT_ROOT


def themed_text(kind: str = "default") -> str:
    """Explicit text colour for labels whose colour changes at runtime.

    Assigning an empty widget stylesheet can stop qfluentwidgets' inherited
    palette colour from applying, so always write an explicit theme-aware
    colour instead of clearing the stylesheet.
    """

    dark = isDarkTheme()
    return {
        "default": "rgba(255, 255, 255, 0.92)" if dark else "rgba(0, 0, 0, 0.90)",
        "danger": "#F58B8B" if dark else "#B42318",
        "warn": "#F3B65A" if dark else "#9A5B00",
        "ok": "#6ED6A0" if dark else "#0F7A43",
        "gold": "#F2C97D" if dark else "#7A5412",
    }.get(kind, "#F2C97D" if dark else "#7A5412")


class HeroBanner(QFrame):
    """The blue gradient banner at the top of the home page."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("heroBanner")
        self.setMinimumHeight(170)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(28, 22, 30, 22)
        layout.setSpacing(20)

        left = QVBoxLayout()
        left.setSpacing(4)
        tag = QLabel("SLAY THE SPIRE   ·   IRONCLAD   ·   AI", self)
        setFont(tag, 11, QFont.Weight.DemiBold)
        tag.setStyleSheet("color: rgba(196, 222, 255, 0.88); background: transparent;")
        left.addWidget(tag)
        title = QLabel("Apotheosis", self)
        setFont(title, 34, QFont.Weight.Bold)
        title.setStyleSheet("color: white; background: transparent;")
        left.addWidget(title)
        subtitle = QLabel("铁甲战士 · 高阶对局启动台", self)
        setFont(subtitle, 16, QFont.Weight.Medium)
        subtitle.setStyleSheet("color: rgba(255, 255, 255, 0.95); background: transparent;")
        left.addWidget(subtitle)
        slogan = QLabel("让神经网络陪你打到心脏；按 P 随时在 Your play 与 Autoplay 之间交接。", self)
        setFont(slogan, 12)
        slogan.setStyleSheet("color: rgba(224, 237, 255, 0.82); background: transparent;")
        slogan.setWordWrap(True)
        left.addWidget(slogan)
        left.addStretch(1)
        layout.addLayout(left, 1)

        right = QVBoxLayout()
        right.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right.setSpacing(4)
        self.badge = QLabel("A20", self)
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setFixedSize(92, 92)
        setFont(self.badge, 28, QFont.Weight.Bold)
        self.badge.setStyleSheet(
            "color: white; background-color: rgba(255, 255, 255, 0.13);"
            "border: 1px solid rgba(255, 255, 255, 0.38); border-radius: 46px;"
        )
        right.addWidget(self.badge, 0, Qt.AlignmentFlag.AlignHCenter)
        self.caption = QLabel("ASCENSION", self)
        self.caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        setFont(self.caption, 10, QFont.Weight.DemiBold)
        self.caption.setStyleSheet("color: rgba(214, 232, 255, 0.8); background: transparent;")
        right.addWidget(self.caption)
        layout.addLayout(right, 0)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        art.paint_hero_backdrop(painter, self.width(), self.height())
        painter.end()


class StatCard(ThemedCard):
    """Compact status tile used on the home page."""

    def __init__(self, title: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setBorderRadius(11)
        self.setMinimumHeight(86)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 11)
        layout.setSpacing(0)
        self.titleLabel = CaptionLabel(title, self)
        setFont(self.titleLabel, 11)
        self.valueLabel = StrongBodyLabel("—", self)
        setFont(self.valueLabel, 16, QFont.Weight.DemiBold)
        self.detailLabel = CaptionLabel("", self)
        setFont(self.detailLabel, 11)
        layout.addWidget(self.titleLabel)
        layout.addWidget(self.valueLabel)
        layout.addWidget(self.detailLabel)

    def set_value(self, value: str, detail: str = "", warning: bool = False) -> None:
        self.valueLabel.setText(value)
        self.detailLabel.setText(detail)
        self.valueLabel.setStyleSheet(
            f"color: {themed_text('warn' if warning else 'default')};"
        )


class HomePage(BasePage):
    def __init__(self, ctl):
        super().__init__(
            ctl,
            "开始",
            "配置本局的核心参数，然后从底部启动；搜索、恢复、路线与路径在左侧进一步设置。",
            parent=ctl,
        )

        self.hero = HeroBanner(self.content)
        self.body.addWidget(self.hero)

        self.stat_cards: dict[str, StatCard] = {}
        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)
        for key, title in (
            ("mode", "开局方式"),
            ("asc", "难度"),
            ("seed", "种子"),
            ("search", "搜索"),
            ("route", "路线 UI"),
            ("env", "环境"),
        ):
            card = StatCard(title, self.content)
            self.stat_cards[key] = card
            stats_row.addWidget(card, 1)
        self.body.addLayout(stats_row)

        self.resume_hint = CaptionLabel(
            "当前为恢复模式：新开局的种子、进阶与流程范围不会发送，改由存档决定。", self.content
        )
        setFont(self.resume_hint, 12)
        self.resume_hint.setWordWrap(True)
        self.resume_hint.hide()
        self.body.addWidget(self.resume_hint)

        # ---- main setup card ----
        self.basic_card = SectionCard(
            "对局设置", "参数会直接传给 sts_bridge.play，展开的高级页还可调整其余全部选项。", FIF.GAME, self.content
        )
        self.asc_slider = Slider(self.basic_card)
        self.asc_slider.setOrientation(Qt.Orientation.Horizontal)
        self.asc_slider.setRange(0, 20)
        self.asc_slider.setSingleStep(1)
        self.asc_slider.setMinimumWidth(260)
        self.asc_spin = SpinBox(self.basic_card)
        self.asc_spin.setRange(0, 20)
        self.asc_spin.setFixedWidth(118)
        self.asc_slider.valueChanged.connect(self.asc_spin.setValue)
        self.asc_spin.valueChanged.connect(self.asc_slider.setValue)
        asc_wrap = QWidget(self.basic_card)
        asc_layout = QHBoxLayout(asc_wrap)
        asc_layout.setContentsMargins(0, 0, 0, 0)
        asc_layout.setSpacing(12)
        asc_layout.addWidget(self.asc_slider, 1)
        asc_layout.addWidget(self.asc_spin, 0)
        asc_wrap.setMinimumWidth(460)
        self.asc_row = self.basic_card.add_row(
            "进阶等级（Ascension）",
            "A0–A20；模型按 A20 训练，推荐保持 20。",
            asc_wrap,
            grow=True,
        )

        self.seed_edit = make_line("留空 = 每局随机种子", 290)
        self.random_seed_button = PushButton("随机", self.basic_card)
        self.random_seed_button.setFixedWidth(66)
        self.random_seed_button.clicked.connect(self._random_seed)
        seed_wrap = QWidget(self.basic_card)
        seed_layout = QHBoxLayout(seed_wrap)
        seed_layout.setContentsMargins(0, 0, 0, 0)
        seed_layout.setSpacing(8)
        seed_layout.addWidget(self.seed_edit, 1)
        seed_layout.addWidget(self.random_seed_button, 0)
        seed_wrap.setMinimumWidth(430)
        self.seed_row = self.basic_card.add_row(
            "种子（Seed）",
            "可输入游戏里的种子字符串；字母 O 视作 0。留空由项目随机选择。",
            seed_wrap,
            grow=True,
        )

        self.start_mode_combo = make_combo(
            [
                ("Your play — 我操作，网络给建议（默认）", "advise"),
                ("Autoplay — 网络自动操作", "autoplay"),
            ],
            310,
        )
        self.basic_card.add_row(
            "开局方式",
            "无论选哪种，游戏里都能按 P 交接；Your play 时网络的选择会高亮在界面上。",
            self.start_mode_combo,
        )

        self.delay_spin = DoubleSpinBox(self.basic_card)
        self.delay_spin.setDecimals(2)
        self.delay_spin.setRange(0.0, 60.0)
        self.delay_spin.setSingleStep(0.25)
        self.delay_spin.setValue(1.0)
        self.delay_spin.setSuffix(" 秒")
        self.delay_spin.setMinimumWidth(150)
        self.basic_card.add_row(
            "自动操作延迟（--delay）",
            "仅网络操作时生效：每一步至少间隔这么久。0 = 尽可能快，1.0 秒为默认。",
            self.delay_spin,
        )

        self.act_combo = make_combo(
            [
                ("完整流程 — 前往心脏（默认）", "full"),
                ("仅 Act 1 — Boss 后停止", "act1"),
                ("到 Act 3 结束 — 不打心脏", "act3"),
            ],
            330,
        )
        self.act_row = self.basic_card.add_row(
            "流程范围",
            "仅对新开局生效；恢复存档时由存档自身决定。",
            self.act_combo,
        )

        self.window_combo = make_combo(
            [
                ("沿用当前/项目记忆", ""),
                ("1280 × 720", "1280x720"),
                ("1600 × 900", "1600x900"),
                ("1920 × 1080", "1920x1080"),
                ("2560 × 1440", "2560x1440"),
                ("重置为默认 1280 × 720", "default"),
            ],
            250,
        )
        self.basic_card.add_row(
            "游戏窗口（--window）",
            "必须是 16:9；选择后会记住，下次默认沿用；选最后一项会重置到 1280×720。",
            self.window_combo,
        )
        self.window_custom_edit = make_line("可选：自定义尺寸，如 1440x810", 250)
        self.basic_card.add_row(
            "自定义窗口尺寸",
            "仅当这里填写了值时才覆盖上面的选择；要求至少 800×450、16:9。",
            self.window_custom_edit,
        )

        self.body.addWidget(self.basic_card)

        # ---- quick links ----
        quick = SectionCard(
            "快捷入口", "更多设置都在左侧导航；这里是最常用的几项。", FIF.FOLDER, self.content
        )
        bar = QWidget(self.content)
        bar_layout = QHBoxLayout(bar)
        bar_layout.setContentsMargins(0, 0, 0, 0)
        bar_layout.setSpacing(10)
        for label, key, icon in (
            ("恢复存档", "resume", FIF.HISTORY),
            ("搜索与模型", "search", FIF.SEARCH),
            ("历史路线 UI", "route", FIF.FIT_PAGE),
            ("环境路径", "environment", FIF.FOLDER),
            ("高级参数", "advanced", FIF.DEVELOPER_TOOLS),
        ):
            button = PushButton(label, bar)
            button.setIcon(icon)
            button.setMinimumHeight(38)
            button.clicked.connect(lambda _=False, page_key=key: self.ctl.goto(page_key))
            bar_layout.addWidget(button, 1)
        quick.add_custom(bar, top=8, bottom=4)
        self.body.addWidget(quick)
        self.body.addStretch(1)

        self.bind_int("ascension", self.asc_spin)
        self.bind_line("seed", self.seed_edit)
        self.bind_combo("start_mode", self.start_mode_combo)
        self.bind_float("delay", self.delay_spin)
        self.bind_combo("act_scope", self.act_combo)
        self.bind_combo("window", self.window_combo)
        self.bind_line("window_custom", self.window_custom_edit)

    def _random_seed(self) -> None:
        self.seed_edit.setText(core.random_seed())
        self.ctl.request_sync()

    def set_seed_and_ascension(self, seed: str, ascension: int) -> None:
        self.seed_edit.setText(seed)
        self.asc_spin.setValue(int(ascension))

    def update_dynamic(self, state: dict[str, Any], plan) -> None:
        resuming = state.get("resume_mode", "none") != "none"
        for widget in (self.asc_row, self.seed_row, self.act_row):
            widget.setEnabled(not resuming)
        self.resume_hint.setVisible(resuming)

        ascension = int(state.get("ascension", 20) or 0)
        if resuming:
            self.hero.badge.setText("R")
            self.hero.caption.setText("RESUME")
            self.stat_cards["asc"].set_value("来自存档", "进阶由存档决定")
            self.stat_cards["seed"].set_value("来自存档", "种子由存档决定")
        else:
            self.hero.badge.setText(f"A{ascension}")
            self.hero.caption.setText("ASCENSION")
            self.stat_cards["asc"].set_value(f"A{ascension}", "模型最佳水平：A20")
            seed = str(state.get("seed", "")).strip().upper()
            if seed:
                self.stat_cards["seed"].set_value(seed, "指定种子")
            elif str(state.get("seed_long", "")).strip():
                self.stat_cards["seed"].set_value("数字种子", str(state.get("seed_long", "")).strip())
            else:
                self.stat_cards["seed"].set_value("随机", "每局由项目随机选择")

        mode = "Autoplay" if state.get("start_mode") == "autoplay" else "Your play"
        self.stat_cards["mode"].set_value(mode, "按 P 可随时交接")

        search_value = str(state.get("search", "off")).strip().lower()
        if not search_value or search_value == "off":
            self.stat_cards["search"].set_value("关闭", "不使用前瞻搜索")
        elif search_value == "full":
            missing = core.full_search_issues(state)
            self.stat_cards["search"].set_value("Full", "Torch 就绪" if not missing else "缺少 Torch 环境", bool(missing))
        else:
            self.stat_cards["search"].set_value("NumPy", f"search = {state.get('search')}")

        route_on = bool(state.get("history_route_enabled"))
        self.stat_cards["route"].set_value("开启" if route_on else "关闭", "地图叠加历史路线" if route_on else "未启用路线 UI")

        if state.get("env_game_json"):
            env_issue_count = 0 if Path(str(state.get("env_game_json"))).exists() else 1
            env_detail = "使用 SELFSTS_GAME_JSON 覆盖"
        else:
            env_issues = core.environment_issues(core.game_paths_for_ui(), state)
            custom_python = str(state.get("runtime_python", "")).strip()
            if custom_python and not core.resolve_path(custom_python).is_file():
                env_issues.append("自定义运行 Python 不存在")
            env_issue_count = len(env_issues)
            env_detail = "游戏 / 模组 / Java" if not env_issues else "见环境路径页"
        self.stat_cards["env"].set_value(
            "就绪" if env_issue_count == 0 else f"{env_issue_count} 项待处理",
            env_detail,
            bool(env_issue_count),
        )


class ResumePage(BasePage):
    def __init__(self, ctl):
        super().__init__(
            ctl,
            "恢复对局",
            "从 Apotheosis 运行目录、任意 autosave 或 Run Resumer 的分层存档继续；种子与进阶由存档决定。",
            parent=ctl,
        )
        self._recent_runs: list[core.BridgeRun] = []

        self.mode_card = SectionCard(
            "恢复方式", "只有选择了 run_dir 或 save 时才会发送 --resume / --resume-save。", FIF.HISTORY, self.content
        )
        self.mode_combo = make_combo(
            [
                ("新开局（不使用 --resume）", "none"),
                ("--resume 运行目录（RUN_DIR + --floor N）", "run_dir"),
                ("--resume-save 任意存档文件", "save"),
            ],
            390,
        )
        self.mode_card.add_row(
            "恢复来源",
            "恢复需要 bridge mod v23 或更高版本；Seed / Ascension 会被忽略并由存档决定。",
            self.mode_combo,
        )
        self.mode_hint = CaptionLabel(
            "选择一种恢复方式后会展开对应的路径与楼层面板。", self.content
        )
        setFont(self.mode_hint, 12)
        self.mode_card.add_custom(self.mode_hint, top=6)
        self.body.addWidget(self.mode_card)

        self.recent_card = SectionCard(
            "从 Apotheosis 运行目录恢复",
            "等价于 --resume RUN_DIR --floor N；从指定楼层的房间入口或战斗结束后的奖励画面继续。",
            FIF.FOLDER,
            self.content,
        )
        self.recent_combo = make_combo([("选择最近运行…", "")], 470)
        self.refresh_runs_button = PushButton("刷新", self.recent_card)
        self.refresh_runs_button.setFixedWidth(66)
        self.refresh_runs_button.clicked.connect(self.refresh_recent_runs)
        recent_wrap = QWidget(self.recent_card)
        recent_layout = QHBoxLayout(recent_wrap)
        recent_layout.setContentsMargins(0, 0, 0, 0)
        recent_layout.setSpacing(8)
        recent_layout.addWidget(self.recent_combo, 1)
        recent_layout.addWidget(self.refresh_runs_button, 0)
        recent_wrap.setMinimumWidth(500)
        self.recent_card.add_row(
            "最近运行（只读扫描 runs/bridge）",
            "选择一个最近运行会自动填入运行目录；如果 result.json 里有楼层，也会一并填入。",
            recent_wrap,
            grow=True,
        )

        self.run_dir_field = PathField(
            "folder", placeholder=r"选择 runs\bridge\… 或 Run Resumer 的运行目录", parent=self.recent_card
        )
        self.run_dir_field.setMinimumWidth(400)
        self.recent_card.add_row(
            "运行目录 RUN_DIR",
            "指向包含该次运行存档的运行文件夹；--floor 指定从哪里继续。",
            self.run_dir_field,
            grow=True,
        )
        self.floor_spin = SpinBox(self.recent_card)
        self.floor_spin.setRange(0, 10000)
        self.floor_spin.setMinimumWidth(150)
        self.recent_card.add_row(
            "恢复楼层（--floor）",
            "使用该楼层房间入口的存档。与“战后继续”互斥地落在同一层，按需要选择。",
            self.floor_spin,
        )
        self.after_fight_switch = make_switch()
        self.recent_card.add_row(
            "从战斗结束后的奖励画面继续（--after-fight）",
            "只搭配 --resume RUN_DIR；会使用该层战斗之后那一份存档，而不是房间入口。",
            self.after_fight_switch,
        )
        self.body.addWidget(self.recent_card)

        self.save_card = SectionCard(
            "从存档文件恢复",
            "--resume-save FILE：任意 autosave、手动复制出的 save，或 Run Resumer 的逐层副本都可以。",
            FIF.SAVE,
            self.content,
        )
        self.save_field = PathField(
            "file",
            "Slay the Spire 存档 (*.autosave *.save *.json);;所有文件 (*)",
            r"例如 bridge-game\saves\… 或原版游戏的 saves\IRONCLAD.autosave",
            self.save_card,
        )
        self.save_field.setMinimumWidth(400)
        self.save_card.add_row(
            "存档文件 FILE",
            "楼层由存档自身决定，不会发送 --floor；此模式也不支持 --after-fight。",
            self.save_field,
            grow=True,
        )
        self.body.addWidget(self.save_card)

        self.resume_notes = SectionCard(
            "恢复提示",
            "",
            FIF.INFO,
            self.content,
        )
        self.resume_notes.add_row(
            "搜索与顾问仍然可用",
            "恢复只替换种子 / 进阶 / 幕信息；延迟、搜索、顾问与界面选项继续按当前设置生效。",
            None,
        )
        self.resume_notes.add_row(
            "不要混用存档文件",
            "运行目录恢复和 --resume-save 是两条互斥路径；界面一次只会发送正在使用的那个。",
            None,
        )
        self.body.addWidget(self.resume_notes)
        self.body.addStretch(1)

        self.recent_combo.currentIndexChanged.connect(self._recent_selected)
        self.bind_combo("resume_mode", self.mode_combo)
        self.bind_line("resume_dir", self.run_dir_field)
        self.bind_int("resume_floor", self.floor_spin)
        self.bind_switch("after_fight", self.after_fight_switch)
        self.bind_line("resume_save", self.save_field)
        self.refresh_recent_runs(select_current=False)

    def refresh_recent_runs(self, select_current: bool = True) -> None:
        current = self.run_dir_field.text().strip()
        self._recent_runs = core.recent_bridge_runs()
        self.recent_combo.blockSignals(True)
        self.recent_combo.clear()
        self.recent_combo.addItem("选择最近运行…", userData="")
        for run in self._recent_runs:
            parts = [run.name, run.when, run.result]
            self.recent_combo.addItem("  ·  ".join(part for part in parts if part), userData=str(run.path))
        if select_current and current:
            for index in range(self.recent_combo.count()):
                if self.recent_combo.itemData(index) == current:
                    self.recent_combo.setCurrentIndex(index)
                    break
        self.recent_combo.blockSignals(False)

    def _recent_selected(self, index: int) -> None:
        if index <= 0:
            return
        path = self.recent_combo.currentData()
        if not path:
            return
        self.run_dir_field.setText(str(path))
        for run in self._recent_runs:
            if str(run.path) == path:
                if run.floor is not None:
                    self.floor_spin.setValue(int(run.floor))
                break
        self.ctl.request_sync()

    def set_resume_mode(self, value: str) -> None:
        set_combo_data(self.mode_combo, value)

    def update_dynamic(self, state: dict[str, Any], plan) -> None:
        mode = state.get("resume_mode", "none")
        self.recent_card.setVisible(mode == "run_dir")
        self.save_card.setVisible(mode == "save")
        self.resume_notes.setVisible(True)
        self.mode_hint.setVisible(mode == "none")
        if mode == "run_dir":
            self.recent_card.setEnabled(True)
            self.save_card.setEnabled(False)
        elif mode == "save":
            self.recent_card.setEnabled(False)
            self.save_card.setEnabled(True)
        else:
            self.recent_card.setEnabled(False)
            self.save_card.setEnabled(False)


class SearchPage(BasePage):
    def __init__(self, ctl):
        super().__init__(
            ctl,
            "搜索与模型",
            "NumPy 搜索无需额外依赖；--search full 使用 PyTorch 训练器的完整前瞻，需要单独的 Torch 环境与检查点。",
            parent=ctl,
        )

        self.status_card = SectionCard(
            "搜索状态", "搜索会在每个决策点模拟多个世界，明显增加每步耗时。", FIF.SEARCH, self.content
        )
        status_wrap = QWidget(self.content)
        status_layout = QVBoxLayout(status_wrap)
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.setSpacing(5)
        self.status_label = StrongBodyLabel("搜索状态", status_wrap)
        setFont(self.status_label, 17, QFont.Weight.DemiBold)
        self.status_detail = CaptionLabel("", status_wrap)
        setFont(self.status_detail, 12)
        self.status_detail.setWordWrap(True)
        self.status_detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        status_layout.addWidget(self.status_label)
        status_layout.addWidget(self.status_detail)
        self.status_card.add_custom(status_wrap, top=8, bottom=4)

        help_bar = QWidget(self.content)
        help_layout = QHBoxLayout(help_bar)
        help_layout.setContentsMargins(0, 0, 0, 0)
        help_layout.setSpacing(8)
        self.search_help_button = PushButton("查看 Full 搜索准备方法", help_bar)
        self.search_help_button.clicked.connect(self.show_search_help)
        self.open_torch_button = PushButton("打开 models/torch 文件夹", help_bar)
        self.open_torch_button.clicked.connect(lambda: self._open_folder(PROJECT_ROOT / "models" / "torch"))
        help_layout.addWidget(self.search_help_button)
        help_layout.addWidget(self.open_torch_button)
        help_layout.addStretch(1)
        self.status_card.add_custom(help_bar, top=4, bottom=4)
        self.body.addWidget(self.status_card)

        self.mode_card = SectionCard(
            "搜索模式", "值直接传给 --search；可下拉选择，也可以手动输入搜索类型表达式。", FIF.SETTING, self.content
        )
        self.search_combo = EditableComboBox(self.mode_card)
        for value in ("off", "combat", "all", "full"):
            self.search_combo.addItem(value)
        self.search_combo.setPlaceholderText("off / combat / all / full / 自定义表达式")
        self.search_combo.setMinimumWidth(340)
        self.mode_card.add_row(
            "搜索模式（--search）",
            "combat：只搜战斗；all：除猜牌外全部；full：训练器的完整 PyTorch 搜索（耗时很长）；也可输入 all,-SHOP 之类的表达式。",
            self.search_combo,
        )
        self.search_device_combo = EditableComboBox(self.mode_card)
        for value in ("auto", "cuda", "cpu", "mps"):
            self.search_device_combo.addItem(value)
        self.search_device_combo.setPlaceholderText("auto")
        self.search_device_combo.setMinimumWidth(230)
        self.mode_card.add_row(
            "Full 搜索设备（--search-device）",
            "auto 优先 cuda，其次 mps，最后 cpu；也可输入具体的 torch device。NumPy 搜索不使用此选项。",
            self.search_device_combo,
        )
        self.body.addWidget(self.mode_card)

        self.tuning_card = SectionCard(
            "搜索调参（NumPy / --search）",
            "全部留空 = 使用模型导出里的默认配置；只有 NumPy 的 combat / all / 自定义搜索会使用这些旋钮。",
            FIF.DEVELOPER_TOOLS,
            self.content,
        )
        definitions = [
            ("search_k", "外战世界数 K", "默认导出值，例 4"),
            ("search_beta", "战斗 β", "默认导出值"),
            ("search_macro_beta", "外战 β", "默认同 β"),
            ("search_max_plies", "战斗最大 ply", "默认导出值，例 8"),
            ("search_macro_max_plies", "外战最大 ply", "默认导出值"),
            ("search_combat_k", "战斗世界数 K", "默认导出值"),
            ("search_horizon_turns", "回合视野 N", "默认导出值，例 1"),
            ("search_procs", "搜索进程数", "默认 4；0 = 主进程"),
            ("search_seed", "搜索随机种子", "默认 0"),
        ]
        tuning_edits = add_line_grid(self.tuning_card, definitions, columns=3)
        for key, edit in tuning_edits.items():
            self.bind_line(key, edit)
        self.body.addWidget(self.tuning_card)

        self.full_card = SectionCard(
            "Full 搜索文件",
            "留空使用项目相对路径：models/torch、其中的 recipe_full.json，以及 .venv-torch/Scripts/python.exe。",
            FIF.FOLDER,
            self.content,
        )
        self.torch_dir_field = PathField("folder", placeholder=r"默认 models\torch", parent=self.full_card)
        self.torch_dir_field.setMinimumWidth(410)
        self.full_card.add_row(
            "检查点目录（--search-torch-dir）",
            "目录里需要 pi3c10.pt、Wp3c10.pt、vp_c10.pt 三个检查点。",
            self.torch_dir_field,
            grow=True,
        )
        self.recipe_field = PathField(
            "file", "JSON (*.json);;所有文件 (*)", r"默认 models\torch\recipe_full.json", self.full_card
        )
        self.recipe_field.setMinimumWidth(410)
        self.full_card.add_row(
            "搜索配方（--search-recipe）",
            "训练器搜索设置 JSON；默认使用检查点目录里的 recipe_full.json。",
            self.recipe_field,
            grow=True,
        )
        self.torch_python_field = PathField(
            "file", "Python 程序 (*.exe);;所有文件 (*)", r"默认 .venv-torch\Scripts\python.exe", self.full_card
        )
        self.torch_python_field.setMinimumWidth(410)
        self.full_card.add_row(
            "Torch Python（--search-python）",
            "必须是安装了 torch 的解释器；Full 搜索会单独用它运行 Agent。不能填主项目的 numpy runtime。",
            self.torch_python_field,
            grow=True,
        )
        self.body.addWidget(self.full_card)
        self.body.addStretch(1)

        self.bind_editable("search", self.search_combo)
        self.bind_editable("search_device", self.search_device_combo)
        self.bind_line("search_torch_dir", self.torch_dir_field)
        self.bind_line("search_recipe", self.recipe_field)
        self.bind_line("search_python", self.torch_python_field)

    @staticmethod
    def _open_folder(path: Path) -> None:
        try:
            path.mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        except Exception:
            pass

    def show_search_help(self) -> None:
        content = (
            "1) 在项目目录安装 uv（https://docs.astral.sh/uv/）。\n"
            "2) PowerShell 里运行：\n"
            "   $env:UV_PROJECT_ENVIRONMENT='.venv-torch'\n"
            "   uv sync --group bridge-torch\n"
            "3) 从项目的 Releases 页面下载 pi3c10.pt、Wp3c10.pt、vp_c10.pt，\n"
            "   放进 models\\torch\\。\n"
            "4) 回到这里把搜索模式设为 full，再点刷新即可。\n\n"
            "没有 GPU 可把 --search-device 设为 cpu（更慢）。\n"
            "完整说明见项目 README.md 的“Search”一节。"
        )
        box = MessageBox("准备 Full 搜索环境", content, self.ctl)
        box.exec()

    def update_dynamic(self, state: dict[str, Any], plan) -> None:
        status, detail = core.search_status(state)
        self.status_label.setText(status)
        search = str(state.get("search", "off")).strip().lower()
        if search == "full":
            missing = core.full_search_issues(state)
            if missing:
                detail = "尚缺少：\n" + "\n".join("• " + item for item in missing)
            else:
                detail = "Torch Python、配方与三个检查点均已找到。"
        self.status_detail.setText(detail)
        if "缺少" in status:
            self.status_label.setStyleSheet(f"color: {themed_text('warn')};")
        elif status.endswith("就绪"):
            self.status_label.setStyleSheet(f"color: {themed_text('ok')};")
        else:
            self.status_label.setStyleSheet(f"color: {themed_text('default')};")


class RoutePage(BasePage):
    def __init__(self, ctl):
        super().__init__(
            ctl,
            "历史路线 UI",
            "把一条历史对局的地图路线叠加到本次游戏中（--history-route）。只是画路线，不会复制奖励或结果。",
            parent=ctl,
        )
        self._records: list[Any] = []
        self._runs_dir: Path | None = None
        self._total_records = 0

        self.route_card = SectionCard(
            "地图路线开关",
            "需要 bridge mod v25；记录里的种子必须与本次对局种子一致，否则启动前会校验失败。",
            FIF.FIT_PAGE,
            self.content,
        )
        self.route_switch = make_switch()
        self.route_card.add_row(
            "启用路线 UI（--history-route）",
            "开关只决定是否发送路径；右侧的 .run 文件可以保留，方便下次继续用。",
            self.route_switch,
        )
        self.route_field = PathField(
            "file",
            "Slay the Spire 对局记录 (*.run);;所有文件 (*)",
            r"选择原版《杀戮尖塔》的 run-history .run 文件",
            self.route_card,
        )
        self.route_field.setMinimumWidth(410)
        self.route_card.add_row(
            "历史对局 .run 文件",
            "记录来自原版游戏的 runs/ 目录；此处只读取它的种子和 path_taken。",
            self.route_field,
            grow=True,
        )
        self.route_summary = CaptionLabel("尚未选择历史路线记录。", self.route_card)
        setFont(self.route_summary, 12)
        self.route_summary.setWordWrap(True)
        self.route_summary.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.route_card.add_custom(self.route_summary, top=4, bottom=4)
        self.body.addWidget(self.route_card)

        self.table_card = SectionCard(
            "最近铁甲战士对局",
            "从原版游戏 runs 目录读取；只列出标准对局。选中一行后可以一键填入种子、进阶并启用路线 UI。",
            FIF.HISTORY,
            self.content,
        )
        self.count_label = CaptionLabel("正在读取历史对局…", self.table_card)
        setFont(self.count_label, 12)
        self.count_label.setWordWrap(True)
        self.count_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.table_card.body.addWidget(self.count_label)

        self.table = TableWidget(self.table_card)
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["结束时间", "进阶", "种子", "结果"])
        self.table.verticalHeader().setVisible(False)
        self.table.setBorderVisible(False)
        self.table.setWordWrap(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setMinimumHeight(260)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.cellDoubleClicked.connect(lambda row, _col: self.use_record(row))
        self.table_card.add_custom(self.table, top=8, bottom=8)

        controls = QWidget(self.table_card)
        controls_layout = QHBoxLayout(controls)
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(8)
        self.use_record_button = PrimaryPushButton("使用所选记录", controls)
        self.use_record_button.setIcon(FIF.ACCEPT)
        self.use_record_button.clicked.connect(self.use_selected)
        self.refresh_history_button = PushButton("刷新列表", controls)
        self.refresh_history_button.setIcon(FIF.SYNC)
        self.refresh_history_button.clicked.connect(self.refresh_history)
        controls_layout.addWidget(self.use_record_button)
        controls_layout.addWidget(self.refresh_history_button)
        controls_layout.addStretch(1)
        self.table_card.add_custom(controls)
        self.body.addWidget(self.table_card)
        self.body.addStretch(1)

        self.bind_switch("history_route_enabled", self.route_switch)
        self.bind_line("history_route", self.route_field)
        self.refresh_history()

    def refresh_history(self) -> None:
        records, total, runs_dir = core.recent_history_runs(limit=50)
        self._records = list(records)
        self._total_records = total
        self._runs_dir = runs_dir
        self.table.setRowCount(0)
        self.table.setRowCount(len(self._records))
        for row, record in enumerate(self._records):
            values = [record.when, f"A{record.ascension}", record.seed, record.result]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column in (0, 1, 3):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item.setToolTip(str(record.path))
                self.table.setItem(row, column, item)
        if self._records:
            self.table.selectRow(0)
            self.count_label.setText(
                f"共找到 {total} 局铁甲战士标准对局，显示最近 {len(self._records)} 局。"
                f" 记录目录：{runs_dir}"
            )
        elif runs_dir is None:
            self.count_label.setText("没有找到游戏 runs 目录；请先在“环境路径”页设置 game_jar。")
        else:
            self.count_label.setText(
                f"未找到铁甲战士标准对局。请先在原版《杀戮尖塔》中完成一局。记录目录：{runs_dir}"
            )

    def _selected_record(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self._records):
            return None
        return self._records[row]

    def use_selected(self) -> None:
        record = self._selected_record()
        if record is None:
            self.ctl.notify("warning", "还没有选择记录", "在列表中选中一条历史对局，或双击它。")
            return
        self.use_record(self.table.currentRow())

    def use_record(self, row: int) -> None:
        if row < 0 or row >= len(self._records):
            return
        record = self._records[row]
        self.route_field.setText(str(record.path))
        self.route_switch.setChecked(True)
        self.ctl.home_page.set_seed_and_ascension(record.seed, record.ascension)
        self.ctl.resume_page.set_resume_mode("none")
        self.ctl.sync_now(force=True)
        self.ctl.notify(
            "success",
            "已填入历史记录",
            f"种子 {record.seed} · A{record.ascension} · {record.result}。已切回新开局并启用路线 UI。",
        )

    def update_dynamic(self, state: dict[str, Any], plan) -> None:
        enabled = bool(state.get("history_route_enabled"))
        path_text = str(state.get("history_route", "")).strip()
        if not enabled:
            self.route_summary.setText("路线 UI 当前关闭；下方仍可挑选记录并一键启用。")
            return
        if not path_text:
            self.route_summary.setText("已启用路线 UI，但尚未选择 .run 记录。")
            return
        record = core.read_history_record(core.resolve_path(path_text))
        if record is None:
            self.route_summary.setText("已启用路线 UI，但当前路径不是可识别的铁甲战士标准 .run 记录。")
            return
        text = f"已选：{record.when} · 进阶 {record.ascension} · 种子 {record.seed} · {record.result}"
        if state.get("resume_mode", "none") == "none":
            chosen = str(state.get("seed", "")).strip().upper()
            if not chosen:
                text += "  ·  需要在开始页填写相同种子"
            elif chosen != record.seed.upper():
                text += "  ·  当前种子不匹配，请重新选用记录"
        else:
            text += "  ·  恢复模式下由存档的种子校验路线"
        self.route_summary.setText(text)


GAME_PATH_FIELDS: tuple[tuple[str, str, str, str, str], ...] = (
    (
        "game_jar",
        "游戏 JAR（game_jar）",
        "必填。游戏安装目录里的 desktop-1.0.jar（Slay the Spire 本体）。",
        "file",
        "Slay the Spire JAR (desktop-1.0.jar);;所有文件 (*)",
    ),
    (
        "java",
        "Java（java）",
        "必填。游戏的 jre\\bin\\java.exe，或任意 Java 8 可执行文件。",
        "file",
        "Java 程序 (java.exe);;所有文件 (*)",
    ),
    (
        "modthespire",
        "ModTheSpire（modthespire）",
        "必填。工坊订阅目录里的 ModTheSpire.jar。",
        "file",
        "ModTheSpire JAR (*.jar);;所有文件 (*)",
    ),
    (
        "basemod",
        "BaseMod（basemod）",
        "必填。BaseMod.jar，找不到时自动识别游戏模组会帮你定位。",
        "file",
        "BaseMod JAR (*.jar);;所有文件 (*)",
    ),
    (
        "communicationmod",
        "CommunicationMod（communicationmod）",
        "必填。CommunicationMod.jar（v1.2.1 或兼容版本）。",
        "file",
        "CommunicationMod JAR (*.jar);;所有文件 (*)",
    ),
)


class EnvironmentPage(BasePage):
    def __init__(self, ctl):
        super().__init__(
            ctl,
            "环境路径",
            "游戏、模组、运行时和搜索解释器的位置；基本路径写入项目根目录的 game.json，环境变量覆盖只对子进程生效。",
            parent=ctl,
        )
        self.game_fields: dict[str, PathField] = {}

        self.overview_card = SectionCard(
            "环境概览", "项目自包含 runtime、模型与桥接模组；不依赖系统 Python、uv 或虚拟环境即可运行。", FIF.APPLICATION, self.content
        )
        overview = QWidget(self.content)
        overview_layout = QVBoxLayout(overview)
        overview_layout.setContentsMargins(0, 0, 0, 0)
        overview_layout.setSpacing(5)
        self.overview_title = StrongBodyLabel("正在检查环境…", overview)
        setFont(self.overview_title, 17, QFont.Weight.DemiBold)
        self.overview_detail = CaptionLabel("", overview)
        setFont(self.overview_detail, 12)
        self.overview_detail.setWordWrap(True)
        self.overview_detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        overview_layout.addWidget(self.overview_title)
        overview_layout.addWidget(self.overview_detail)
        self.overview_card.add_custom(overview, top=8, bottom=4)
        self.body.addWidget(self.overview_card)

        self.runtime_card = SectionCard(
            "运行 Python",
            "执行 Agent 的解释器。默认用项目自带的 runtime\\python\\python.exe，也可以选已经装好本项目依赖的虚拟环境解释器。",
            FIF.DEVELOPER_TOOLS,
            self.content,
        )
        self.runtime_python_field = PathField(
            "file",
            "Python 程序 (python.exe);;所有文件 (*)",
            str(core.RUNTIME_PYTHON),
            self.runtime_card,
        )
        self.runtime_python_field.setMinimumWidth(410)
        self.runtime_card.add_row(
            "启动 Agent 的 Python",
            "留空 = 使用内置 runtime；如果填写，必须是存在且能运行 sts_bridge 的 Python 可执行文件。",
            self.runtime_python_field,
            grow=True,
        )
        self.body.addWidget(self.runtime_card)

        self.required_card = SectionCard(
            "游戏与本体的模组（必需）",
            "这五个路径会写入 game.json；缺失或拼错时，底部状态会立即提示。",
            FIF.GAME,
            self.content,
        )
        for key, title, desc, kind, filters in GAME_PATH_FIELDS:
            field = PathField(kind, filters, self._placeholder_for(key), self.required_card)
            field.setMinimumWidth(410)
            self.game_fields[key] = field
            self.required_card.add_row(title, desc, field, grow=True)
        self.body.addWidget(self.required_card)

        self.optional_card = SectionCard(
            "可选组件与隔离运行目录",
            "留空则使用项目默认值：mod\\SelfStsBridge.jar、mod\\SelfStsLaunch.jar、bridge-game；RNG Fix 仅在启用 --rng-fix 时需要。",
            FIF.FOLDER,
            self.content,
        )
        optional_defs = (
            (
                "rngfix",
                "RNG Fix（rngfix）",
                "可选。工坊里的 rngFix.jar；在高级参数里开启 RNG Fix 时必须提供。",
                "file",
                "RNG Fix JAR (*.jar);;所有文件 (*)",
            ),
            (
                "bridge_mod",
                "Bridge Mod（bridge_mod）",
                "可选。开发用的 SelfStsBridge.jar；默认使用项目 mod 目录里的构建。",
                "file",
                "Bridge Mod JAR (*.jar);;所有文件 (*)",
            ),
            (
                "launcher",
                "启动器 JAR（launcher）",
                "可选。SelfStsLaunch.jar，启动带隔离 home 的游戏进程；默认使用项目 mod 目录里的构建。",
                "file",
                "Launcher JAR (*.jar);;所有文件 (*)",
            ),
            (
                "game_dir",
                "隔离运行目录（game_dir）",
                "可选。桥接运行使用的游戏 home / 存档副本目录；默认是项目下 bridge-game。",
                "folder",
                "",
            ),
        )
        for key, title, desc, kind, filters in optional_defs:
            field = PathField(kind, filters, self._placeholder_for(key), self.optional_card)
            field.setMinimumWidth(410)
            self.game_fields[key] = field
            self.optional_card.add_row(title, desc, field, grow=True)
        self.body.addWidget(self.optional_card)

        action_bar = QWidget(self.content)
        action_layout = QHBoxLayout(action_bar)
        action_layout.setContentsMargins(0, 2, 0, 0)
        action_layout.setSpacing(8)
        self.auto_detect_button = PrimaryPushButton("自动识别游戏与模组", action_bar)
        self.auto_detect_button.setIcon(FIF.SYNC)
        self.auto_detect_button.clicked.connect(self.auto_detect)
        self.save_paths_button = PushButton("保存路径并校验", action_bar)
        self.save_paths_button.setIcon(FIF.SAVE)
        self.save_paths_button.clicked.connect(self.save_and_report)
        self.open_project_button = PushButton("打开项目文件夹", action_bar)
        self.open_project_button.setIcon(FIF.FOLDER)
        self.open_project_button.clicked.connect(lambda: self._open_path(PROJECT_ROOT))
        action_layout.addWidget(self.auto_detect_button)
        action_layout.addWidget(self.save_paths_button)
        action_layout.addWidget(self.open_project_button)
        action_layout.addStretch(1)
        self.body.addWidget(action_bar)
        self.path_note = CaptionLabel(
            f"路径写入：{PROJECT_ROOT / 'game.json'}  ·  自动识别会调用项目里的 setup_game.py 并替换为它检测到的路径。",
            self.content,
        )
        setFont(self.path_note, 11)
        self.path_note.setWordWrap(True)
        self.path_note.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.body.addWidget(self.path_note)

        self.env_card = SectionCard(
            "环境变量覆盖（只影响本次启动）",
            "通常不需要填写。环境变量优先于 game.json；用于测试另一份配置、另一套模组 jar 或临时英文界面。",
            FIF.SETTING,
            self.content,
        )
        self.language_combo = make_combo(
            [
                ("简体中文 — SELFSTS_LANGUAGE=ZHS（默认）", "ZHS"),
                ("English — SELFSTS_LANGUAGE=ENG", "ENG"),
                ("不设置（沿用项目默认 ZHS）", ""),
            ],
            360,
        )
        self.bind_combo("language", self.language_combo)
        self.env_card.add_row(
            "界面语言（SELFSTS_LANGUAGE）",
            "项目默认用 ZHS；这里影响桥接隔离档案里的游戏界面语言。",
            self.language_combo,
        )
        self.env_game_json_field = PathField(
            "file", "JSON (*.json);;所有文件 (*)", "SELFSTS_GAME_JSON：另一份 game.json（可选）", self.env_card
        )
        self.env_game_json_field.setMinimumWidth(410)
        self.env_card.add_row(
            "SELFSTS_GAME_JSON",
            "设置后项目不读项目根目录的 game.json，而是用这份；环境概览会按此提示另一份配置。",
            self.env_game_json_field,
            grow=True,
        )
        self.env_game_dir_field = PathField(
            "folder", placeholder="SELFSTS_GAME_DIR：覆盖 bridge-game 目录", parent=self.env_card
        )
        self.env_game_dir_field.setMinimumWidth(410)
        self.env_card.add_row(
            "SELFSTS_GAME_DIR",
            "覆盖 game.json 的 game_dir：隔离 home / 存档副本将放进这个文件夹。",
            self.env_game_dir_field,
            grow=True,
        )
        self.env_mod_jar_field = PathField(
            "file", "JAR (*.jar);;所有文件 (*)", "SELFSTS_MOD_JAR：另一份 SelfStsBridge.jar", self.env_card
        )
        self.env_mod_jar_field.setMinimumWidth(410)
        self.env_card.add_row(
            "SELFSTS_MOD_JAR",
            "覆盖 bridge_mod：测试另一个构建的桥接模组。",
            self.env_mod_jar_field,
            grow=True,
        )
        self.env_launch_jar_field = PathField(
            "file", "JAR (*.jar);;所有文件 (*)", "SELFSTS_LAUNCH_JAR：另一份 SelfStsLaunch.jar", self.env_card
        )
        self.env_launch_jar_field.setMinimumWidth(410)
        self.env_card.add_row(
            "SELFSTS_LAUNCH_JAR",
            "覆盖 launcher：测试另一个 Java 启动器构建。",
            self.env_launch_jar_field,
            grow=True,
        )
        self.body.addWidget(self.env_card)
        self.body.addStretch(1)

        self.bind_line("runtime_python", self.runtime_python_field)
        self.bind_line("env_game_json", self.env_game_json_field)
        self.bind_line("env_game_dir", self.env_game_dir_field)
        self.bind_line("env_mod_jar", self.env_mod_jar_field)
        self.bind_line("env_launch_jar", self.env_launch_jar_field)
        self.reload_game_fields()

    @staticmethod
    def _placeholder_for(key: str) -> str:
        defaults = core.default_optional_game_paths()
        if key in defaults and defaults[key]:
            return defaults[key]
        return {
            "game_jar": r"Steam\...\SlayTheSpire\desktop-1.0.jar",
            "java": r"Steam\...\SlayTheSpire\jre\bin\java.exe",
            "modthespire": r"工坊\...\ModTheSpire.jar",
            "basemod": r"工坊\...\BaseMod.jar",
            "communicationmod": r"工坊\...\CommunicationMod.jar",
            "rngfix": r"RNG Fix 的 rngFix.jar（可选）",
        }.get(key, "")

    @staticmethod
    def _open_path(path: Path) -> None:
        try:
            path.mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        except Exception:
            pass

    def reload_game_fields(self) -> None:
        values = core.game_paths_for_ui()
        for key, field in self.game_fields.items():
            field.setText(values.get(key, ""))

    def game_path_values(self) -> dict[str, str]:
        return {key: field.text().strip() for key, field in self.game_fields.items()}

    def commit_game_paths(self) -> list[str]:
        errors = core.save_game_paths(self.game_path_values())
        self.reload_game_fields()
        return errors

    def _after_paths_changed(self) -> None:
        self.ctl.sync_now(force=True)
        self.ctl.route_page.refresh_history()

    def save_and_report(self) -> None:
        save_errors = self.commit_game_paths()
        self._after_paths_changed()
        plan = self.ctl.current_plan
        issues = core.environment_issues(self.game_paths_for_ui(), self.ctl.state)
        # A game-JSON override intentionally replaces this file, so don't flag its old contents then.
        if self.ctl.state.get("env_game_json"):
            issues = []
        if save_errors or issues:
            text = "\n".join((save_errors + issues)[:8])
            self.ctl.notify("error", "路径还需要处理", text.replace("\n", "  ·  "))
        else:
            self.ctl.notify("success", "路径已保存", "game.json 已更新，基础环境校验通过。")

    def auto_detect(self) -> None:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            code, output = core.auto_detect_game()
        finally:
            QApplication.restoreOverrideCursor()
        if code == 0:
            self.reload_game_fields()
            self._after_paths_changed()
            self.ctl.notify("success", "已自动识别", "game.json 已用项目 setup_game.py 的检测结果更新。")
        else:
            self.ctl.log_page.append(f"[auto-detect] 退出码 {code}\n{output}\n")
            self.ctl.notify("error", "自动识别失败", "详情已写入运行日志；请手动填写游戏或模组路径。")

    def update_dynamic(self, state: dict[str, Any], plan) -> None:
        if state.get("env_game_json"):
            issues = []
            if not core.resolve_path(str(state.get("env_game_json"))).is_file():
                issues = [f"SELFSTS_GAME_JSON 指向的文件不存在：{state.get('env_game_json')}"]
            source_note = "当前使用 SELFSTS_GAME_JSON 覆盖 game.json。"
        else:
            issues = core.environment_issues(core.game_paths_for_ui(), state)
            source_note = "当前读取项目根目录的 game.json。" if core.GAME_JSON.exists() else "尚未找到 game.json；请先自动识别或填写路径。"
        custom_python = str(state.get("runtime_python", "")).strip()
        if custom_python and not core.resolve_path(custom_python).is_file():
            issues = issues + [f"自定义运行 Python 不存在：{custom_python}"]

        if issues:
            self.overview_title.setText(f"发现 {len(issues)} 个环境问题")
            self.overview_title.setStyleSheet(f"color: {themed_text('warn')};")
        else:
            self.overview_title.setText("基础环境已就绪")
            self.overview_title.setStyleSheet(f"color: {themed_text('ok')};")
        lines = [source_note]
        if issues:
            lines += ["• " + item for item in issues[:4]]
            if len(issues) > 4:
                lines.append(f"… 还有 {len(issues) - 4} 项")
        lines += [
            f"Apotheosis 1.6.0 · waitfortea/sts-Apotheosis · 项目：{PROJECT_ROOT}",
            f"当前界面：PyQt6-Fluent-Widgets (qfluentwidgets) · 启动 Python：{sys.executable}",
        ]
        self.overview_detail.setText("\n".join(lines))


class AdvancedPage(BasePage):
    def __init__(self, ctl):
        super().__init__(
            ctl,
            "高级参数",
            "其余启动选项都在这里。默认值就是项目推荐的正常对局配置；带“开发者”字样的选项一般不需要动。",
            parent=ctl,
        )

        # ---- run mode / policy ----
        self.mode_card = SectionCard(
            "运行模式与策略",
            "默认使用 shadow + net 神经网络。log / random / replay 是诊断或对比用，可能不进行正常整局对局。",
            FIF.DEVELOPER_TOOLS,
            self.content,
        )
        self.mode_combo = make_combo(
            [("shadow — 与影子引擎逐步对局（默认）", "shadow"), ("log — 只启动并记录日志", "log")], 320
        )
        self.policy_combo = make_combo(
            [
                ("net — 神经网络（默认）", "net"),
                ("random — 随机动作", "random"),
                ("biased — 带偏好的随机", "biased"),
                ("replay — 按动作 JSON 回放", "replay"),
            ],
            300,
        )
        self.character_combo = make_combo(
            [
                ("自动 — net 默认铁甲战士", ""),
                ("铁甲战士（ironclad）", "ironclad"),
                ("静默猎手（silent）", "silent"),
                ("故障机器人（defect）", "defect"),
                ("观者（watcher）", "watcher"),
            ],
            300,
        )
        self.actions_edit = make_line("JSON 动作列表，或保存该列表的文件路径（仅 replay 策略）", 300)
        self.seed_long_edit = make_line("可选：整数种子；与开始页的种子字符串互斥", 300)
        self.policy_seed_spin = SpinBox(self.mode_card)
        self.policy_seed_spin.setRange(-2147483648, 2147483647)
        self.policy_seed_spin.setMinimumWidth(170)
        self.name_edit = make_line("默认 bridge（运行目录名会带时间）", 240)
        self.timeout_edit = make_line("留空 = 自动（完整局 10800 秒；Act1 为 600 秒）", 260)
        self.mode_card.add_row("启动模式（--mode）", "正常对局请用 shadow；log 仅启动并停止，不是游戏策略。", self.mode_combo)
        self.mode_card.add_row("策略（--policy）", "默认 net；random/biased/replay 用于测试或调试。", self.policy_combo)
        self.mode_card.add_row(
            "角色（--character）",
            "当前神经网络只支持铁甲战士；其他角色仅在非 net 策略下可用于调试。",
            self.character_combo,
        )
        self.mode_card.add_row("数字种子（--seed-long）", "种子字符串与数字种子互斥；一般优先用开始页的种子或留空随机。", self.seed_long_edit, grow=True)
        self.mode_card.add_row("策略随机种子（--policy-seed）", "默认 0；只影响 random/biased 等策略的随机性。", self.policy_seed_spin)
        self.mode_card.add_row("回放动作（--actions）", "仅 replay 策略使用：一个 env action 的 JSON 列表，或包含列表的文件。", self.actions_edit, grow=True)
        self.mode_card.add_row("运行名称（--name）", "默认 bridge；也可在恢复时帮助区分运行目录。", self.name_edit)
        self.mode_card.add_row("超时（--timeout）", "秒。留空使用项目默认；Your play 默认有更长的等待时间。", self.timeout_edit)
        self.body.addWidget(self.mode_card)

        # ---- models / prediction / HUD ----
        self.model_card = SectionCard(
            "模型、预测与 HUD",
            "默认值适用于自带的 pi3c10 模型；如果改模型，请确认导出目录包含 agent.json 和 agent.npz。",
            FIF.ROBOT,
            self.content,
        )
        self.model_field = PathField("folder", placeholder=r"默认 models\pi3c10", parent=self.model_card)
        self.model_field.setMinimumWidth(410)
        self.w_model_field = PathField("folder", placeholder="默认自动（完整 A20 心脏对局）", parent=self.model_card)
        self.w_model_field.setMinimumWidth(410)
        self.v_model_field = PathField("folder", placeholder="默认自动；填 none 可关闭", parent=self.model_card)
        self.v_model_field.setMinimumWidth(410)
        self.predict_combo = make_combo(
            [
                ("默认 — 关闭（推荐）", "default"),
                ("开启（--predict）：先完整模拟一遍再开始", "on"),
                ("关闭（--no-predict）", "off"),
                ("自动（--predict-auto）：无搜索时预测", "auto"),
            ],
            320,
        )
        self.hud_switch = make_switch()
        self.hud_procs_spin = SpinBox(self.model_card)
        self.hud_procs_spin.setRange(0, 64)
        self.hud_procs_spin.setMinimumWidth(150)
        self.hud_procs_spin.setSuffix(" 个进程")
        self.model_card.add_row("主模型（--model）", "网络导出目录，或 PREFIX.{json,npz} 的前缀；留空使用项目默认。", self.model_field, grow=True)
        self.model_card.add_row("地图胜率模型（--w-model）", "可选的地图胜率显示模型；留空 = 项目自动；none = 关闭。", self.w_model_field, grow=True)
        self.model_card.add_row("战斗胜率模型（--v-model）", "可选的战斗胜率显示模型；留空 = 项目自动；none = 关闭。", self.v_model_field, grow=True)
        self.model_card.add_row("开局前预测（--predict）", "默认关闭。开启后会在游戏开始前先在模拟器里完整跑一遍，耗时很长。", self.predict_combo)
        self.model_card.add_row("HUD 统计面板（--hud）", "在游戏窗口内显示免费击杀、按 rollouts 的胜率估算等统计。", self.hud_switch)
        self.model_card.add_row("HUD 工作进程数（--hud-procs）", "默认 4；游戏卡顿时降低，0 = 不做胜率估算。", self.hud_procs_spin)
        self.body.addWidget(self.model_card)

        # ---- behavior / overlay / toggles ----
        self.behavior_card = SectionCard(
            "行为、界面与开关",
            "默认值即常规体验；verbose-game-log 只用于短时间诊断。",
            FIF.SETTING,
            self.content,
        )
        self.advisor_switch = make_switch()
        self.summary_switch = make_switch()
        self.keep_open_switch = make_switch()
        self.verbose_switch = make_switch()
        self.screen_shake_switch = make_switch()
        self.check_jar_switch = make_switch()
        self.open_portal_switch = make_switch()
        self.take_free_kills_switch = make_switch()
        self.rng_fix_combo = make_combo(
            [
                ("自动 — 默认关闭；恢复带 RNG Fix 的运行时沿用", "auto"),
                ("开启（--rng-fix）— 使用 game.json 的 rngfix", "on"),
                ("关闭（--no-rng-fix）", "off"),
            ],
            380,
        )
        self.recover_combo = make_combo(
            [
                ("自动 — Your play 时开；Autoplay 时关", "auto"),
                ("开启（--recover）", "on"),
                ("关闭（--no-recover）", "off"),
            ],
            330,
        )
        self.resync_combo = make_combo(
            [
                ("自动 — 按当前模式使用项目默认", "auto"),
                ("开启（--refusal-resync）", "on"),
                ("关闭（--no-refusal-resync）", "off"),
            ],
            330,
        )
        self.pause_spin = DoubleSpinBox(self.behavior_card)
        self.pause_spin.setDecimals(2)
        self.pause_spin.setRange(0.0, 600.0)
        self.pause_spin.setSingleStep(0.25)
        self.pause_spin.setSuffix(" 秒")
        self.pause_spin.setMinimumWidth(150)
        self.fps_edit = make_line("留空 = 项目默认（60）", 200)
        self.behavior_card.add_row("顾问与 P 键接管（--advisor）", "默认开启。关闭后无顾问、不能 Your play；需配合 Autoplay。", self.advisor_switch)
        self.skip_controller_switch = make_switch()
        self.behavior_card.add_row(
            "跳过手柄 DirectInput 初始化（兼容补丁）",
            "如果 Windows 的 DirectInput 初始化失败，会在游戏窗口激活时闪退。开启后桥接模组在启动阶段把 CInputHelper 标记为已初始化，跳过手柄初始化；键盘、鼠标和其他输入不受影响。需要游戏手柄时请关闭。",
            self.skip_controller_switch,
        )
        self.behavior_card.add_row("结束后输出战报（--summary）", "终端与 summary.txt 的整局统计表；默认开启。", self.summary_switch)
        self.behavior_card.add_row("结束后保持游戏打开（--keep-open）", "默认关闭：Agent 写出结果后自动关闭游戏。", self.keep_open_switch)
        self.behavior_card.add_row(
            "详细游戏日志（--verbose-game-log）",
            "只用于短时间诊断：可能明显增加内存占用并让游戏卡死；正常运行请关。",
            self.verbose_switch,
        )
        self.behavior_card.add_row("屏幕震动（--turn-on-screen-shake）", "默认关闭；仅影响观感。", self.screen_shake_switch)
        self.behavior_card.add_row("校验游戏 JAR（关闭 = --no-check-jar）", "默认开启并推荐保持；不同版本可能逐步与模拟器偏差。", self.check_jar_switch)
        self.behavior_card.add_row("开启秘密传送门（--open-portal）", "默认开启；关闭会保留原版 800 秒游玩时间门槛，并在第三幕地图等待。", self.open_portal_switch)
        self.behavior_card.add_row("免费击杀（--take-free-kills）", "默认开启；仅网络策略有效，可由免费击杀替代训练中的惩罚动作。", self.take_free_kills_switch)
        self.behavior_card.add_row("RNG Fix（--rng-fix）", "需要先订阅 RNG Fix 并在 game.json 设置 rngfix；否则请保持自动。", self.rng_fix_combo)
        self.behavior_card.add_row("失步恢复（--recover）", "默认：Your play 时开启，Autoplay 时关闭；按需显式覆盖。", self.recover_combo)
        self.behavior_card.add_row("拒绝命令后的重新对齐（--refusal-resync）", "默认自动；与 --recover 独立。", self.resync_combo)
        self.behavior_card.add_row("画面停留（--pause）", "暂停在选牌/奖励等画面上的秒数，用于观看；不影响自动操作间隔。", self.pause_spin)
        self.behavior_card.add_row("帧率上限（--fps）", "关闭垂直同步并设置帧率上限；10 对应引擎 tick，默认 60。", self.fps_edit)
        self.body.addWidget(self.behavior_card)

        # ---- developer checks ----
        self.developer_card = SectionCard(
            "开发者检查（失步恢复验证）",
            "用于验证桥接模组状态写入的 x-ray / 采样开关；正常对局请保持 0 / 留空。",
            FIF.DEVELOPER_TOOLS,
            self.content,
        )
        self.recover_check_spin = SpinBox(self.developer_card)
        self.recover_check_spin.setRange(0, 1000000)
        self.recover_adopt_spin = SpinBox(self.developer_card)
        self.recover_adopt_spin.setRange(0, 1000000)
        self.recover_polls_edit = make_line("默认 5 次轮询（每次约 0.1 秒）", 240)
        self.developer_card.add_row("每 N 个决策对比状态（--recover-check）", "0 = 关闭；在 Autoplay 下每 N 个决策请求游戏状态并与影子引擎比较，不接管状态。", self.recover_check_spin)
        self.developer_card.add_row("每 N 个决策采纳状态（--recover-adopt-every）", "0 = 关闭；即使两者同步也采纳游戏状态，用来验证状态读取。", self.recover_adopt_spin)
        self.developer_card.add_row("回复轮询次数（--recover-check-polls）", "给游戏回复的轮询次数，每次约 0.1 秒；留空 = 5。", self.recover_polls_edit)
        self.body.addWidget(self.developer_card)

        # ---- appearance ----
        self.appearance_card = SectionCard(
            "界面外观", "主题只影响这个启动器窗口，不影响游戏或模型。", FIF.BRUSH, self.content
        )
        self.theme_combo = make_combo(
            [("浅色（Light）", "light"), ("深色（Dark）", "dark"), ("跟随系统（Auto）", "auto")], 240
        )
        self.appearance_card.add_row("启动器主题", "切换后立即生效并保存到 launcher_config.json。", self.theme_combo)
        self.body.addWidget(self.appearance_card)
        self.body.addStretch(1)

        # bind all advanced controls to state through the base page
        self.bind_combo("mode", self.mode_combo)
        self.bind_combo("policy", self.policy_combo)
        self.bind_combo("character", self.character_combo)
        self.bind_line("actions", self.actions_edit)
        self.bind_line("seed_long", self.seed_long_edit)
        self.bind_int("policy_seed", self.policy_seed_spin)
        self.bind_line("name", self.name_edit)
        self.bind_line("timeout", self.timeout_edit)
        self.bind_line("model", self.model_field)
        self.bind_line("w_model", self.w_model_field)
        self.bind_line("v_model", self.v_model_field)
        self.bind_combo("predict_mode", self.predict_combo)
        self.bind_switch("hud", self.hud_switch)
        self.bind_int("hud_procs", self.hud_procs_spin)
        self.bind_switch("advisor", self.advisor_switch)
        self.bind_switch("skip_controller_input", self.skip_controller_switch)
        self.bind_switch("summary", self.summary_switch)
        self.bind_switch("keep_open", self.keep_open_switch)
        self.bind_switch("verbose_game_log", self.verbose_switch)
        self.bind_switch("turn_on_screen_shake", self.screen_shake_switch)
        self.bind_switch("check_jar", self.check_jar_switch)
        self.bind_switch("open_portal", self.open_portal_switch)
        self.bind_switch("take_free_kills", self.take_free_kills_switch)
        self.bind_combo("rng_fix", self.rng_fix_combo)
        self.bind_combo("recover", self.recover_combo)
        self.bind_combo("refusal_resync", self.resync_combo)
        self.bind_float("pause", self.pause_spin)
        self.bind_line("fps", self.fps_edit)
        self.bind_int("recover_check", self.recover_check_spin)
        self.bind_int("recover_adopt_every", self.recover_adopt_spin)
        self.bind_line("recover_check_polls", self.recover_polls_edit)
        self.bind_combo("theme", self.theme_combo)


class LogPage(BasePage):
    def __init__(self, ctl):
        super().__init__(
            ctl,
            "运行日志",
            "后台进程就是真实的 sts_bridge.play；这里显示它的完整命令行与实时输出。",
            parent=ctl,
        )
        self.command_card = SectionCard(
            "启动命令预览", "与点击启动时实际运行的命令一致（包含环境变量覆盖）。", FIF.COMMAND_PROMPT, self.content
        )
        self.command_edit = TextEdit(self.command_card)
        self.command_edit.setReadOnly(True)
        self.command_edit.setMinimumHeight(118)
        self.command_edit.setFont(QFont("Consolas", 10))
        self.command_edit.setPlaceholderText("等待配置参数…")
        self.command_card.add_custom(self.command_edit, top=8, bottom=4)
        command_buttons = QWidget(self.command_card)
        command_buttons_layout = QHBoxLayout(command_buttons)
        command_buttons_layout.setContentsMargins(0, 0, 0, 0)
        self.copy_command_button = PushButton("复制命令", command_buttons)
        self.copy_command_button.setIcon(FIF.COPY)
        self.copy_command_button.clicked.connect(self.copy_command)
        self.open_logs_button = PushButton("打开 launcher_logs", command_buttons)
        self.open_logs_button.setIcon(FIF.FOLDER)
        self.open_logs_button.clicked.connect(self._open_logs_folder)
        command_buttons_layout.addWidget(self.copy_command_button)
        command_buttons_layout.addWidget(self.open_logs_button)
        command_buttons_layout.addStretch(1)
        self.command_card.add_custom(command_buttons)
        self.body.addWidget(self.command_card)

        self.output_card = SectionCard(
            "实时输出", "与终端运行 play.cmd 同样的输出；自动滚动到底部。", FIF.COMMAND_PROMPT, self.content
        )
        self.output_edit = TextEdit(self.output_card)
        self.output_edit.setReadOnly(True)
        self.output_edit.setMinimumHeight(360)
        self.output_edit.setFont(QFont("Consolas", 10))
        self.output_edit.setPlaceholderText("启动后这里会显示 sts_bridge.play 的实时输出…")
        self.output_card.add_custom(self.output_edit, top=8, bottom=4)
        output_buttons = QWidget(self.output_card)
        output_layout = QHBoxLayout(output_buttons)
        output_layout.setContentsMargins(0, 0, 0, 0)
        self.clear_output_button = PushButton("清空日志", output_buttons)
        self.clear_output_button.setIcon(FIF.BROOM)
        self.clear_output_button.clicked.connect(self.clear_output)
        output_layout.addWidget(self.clear_output_button)
        output_layout.addStretch(1)
        self.output_card.add_custom(output_buttons)
        self.body.addWidget(self.output_card)
        self.body.addStretch(1)

    def set_command_text(self, text: str) -> None:
        if self.command_edit.toPlainText() != text:
            self.command_edit.setPlainText(text)

    def append(self, text: str) -> None:
        if not text:
            return
        cursor = self.output_edit.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(text)
        self.output_edit.setTextCursor(cursor)
        self.output_edit.ensureCursorVisible()

    def clear_output(self) -> None:
        self.output_edit.clear()

    def copy_command(self) -> None:
        QApplication.clipboard().setText(self.command_edit.toPlainText())
        self.ctl.notify("success", "已复制命令", "命令预览已复制到剪贴板。")

    def _open_logs_folder(self) -> None:
        try:
            core.LOG_DIR.mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(core.LOG_DIR)))
        except Exception:
            pass


class FooterBar(QFrame):
    def __init__(self, ctl):
        super().__init__(ctl)
        self.setObjectName("launchFooter")
        self.setStyleSheet(
            "QFrame#launchFooter {"
            " background-color: rgba(127, 127, 127, 0.06);"
            " border-top: 1px solid rgba(127, 127, 127, 0.20);"
            "}"
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.progress = IndeterminateProgressBar(self, start=False)
        self.progress.setFixedHeight(3)
        self.progress.hide()
        outer.addWidget(self.progress)

        body = QWidget(self)
        layout = QHBoxLayout(body)
        layout.setContentsMargins(26, 9, 24, 10)
        layout.setSpacing(14)
        text_column = QVBoxLayout()
        text_column.setSpacing(0)
        self.statusLabel = BodyLabel("准备就绪", body)
        setFont(self.statusLabel, 14, QFont.Weight.DemiBold)
        self.summaryLabel = CaptionLabel("", body)
        setFont(self.summaryLabel, 12)
        text_column.addWidget(self.statusLabel)
        text_column.addWidget(self.summaryLabel)
        layout.addLayout(text_column, 1)

        self.resetButton = TransparentPushButton("恢复默认", body)
        self.stopButton = PushButton("停止", body)
        self.stopButton.setIcon(FIF.CANCEL)
        self.stopButton.setEnabled(False)
        self.startButton = PrimaryPushButton("启动 Apotheosis", body)
        self.startButton.setIcon(FIF.PLAY)
        self.startButton.setFixedHeight(40)
        self.startButton.setMinimumWidth(178)
        layout.addWidget(self.resetButton, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.stopButton, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.startButton, 0, Qt.AlignmentFlag.AlignVCenter)
        outer.addWidget(body)

    def set_running(self, running: bool) -> None:
        self.startButton.setEnabled(not running)
        self.stopButton.setEnabled(running)
        self.resetButton.setEnabled(not running)
        if running:
            self.progress.show()
            self.progress.start()
        else:
            self.progress.stop()
            self.progress.hide()


class ApotheosisWindow(FluentWindow):
    def __init__(self):
        super().__init__()
        self.state, self._load_warning = core.load_settings()
        self.current_plan = core.build_launch(self.state)
        self._last_signature: str | None = None
        self._theme_value: str | None = None
        self._running = False
        self._stopping = False
        self._closing = False
        self._sync_scheduled = False
        self._nav_expanded = False
        self._log_handle = None
        self._last_log_path: Path | None = None

        self._init_window()
        self._setup_center_layout()
        self._apply_theme(str(self.state.get("theme", "light")))
        self._build_pages()
        self._build_footer()
        self._load_into_pages()
        self._setup_process()
        self._setup_timer()
        self.advanced_page.theme_combo.currentIndexChanged.connect(self._on_theme_selected)
        self.goto("home")
        self._last_signature = None
        self.sync_now(force=True)
        QTimer.singleShot(600, self._startup_notices)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._nav_expanded:
            self._nav_expanded = True
            try:
                self.navigationInterface.expand(useAni=False)
            except Exception:
                pass

    # ------------------------------------------------------------------ setup
    def _init_window(self) -> None:
        self.setWindowTitle("Apotheosis 启动器")
        try:
            self.setWindowIcon(FIF.GAME.icon())
        except Exception:
            pass
        self.resize(1320, 900)
        self.setMinimumSize(1130, 760)
        self.setCustomBackgroundColor(QColor(243, 247, 253), QColor(20, 23, 31))
        # The scene is painted below; do not let Windows Mica paint over it.
        try:
            self.setMicaEffectEnabled(False)
        except Exception:
            pass
        setThemeColor(QColor("#A97024"))
        try:
            self.navigationInterface.setExpandWidth(212)
            self.navigationInterface.setMinimumExpandWidth(990)
        except Exception:
            pass
        screen = QApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            self.move(geo.center().x() - self.width() // 2, geo.center().y() - self.height() // 2)

    def paintEvent(self, event) -> None:
        # Draw the custom Slay-the-Spire-inspired scene behind Fluent children.
        # The parent paints its background first; our layer replaces it while
        # transparent scroll areas and cards blend over it.
        super().paintEvent(event)
        painter = QPainter(self)
        art.paint_window_backdrop(painter, self.width(), self.height(), isDarkTheme())
        painter.end()

    def _setup_center_layout(self) -> None:
        # FluentWindow's widgetLayout already owns stackedWidget; leave the
        # navigation intact and add a persistent footer below the pages.
        self.widgetLayout.removeWidget(self.stackedWidget)
        self.centerLayout = QVBoxLayout()
        self.centerLayout.setContentsMargins(0, 0, 0, 0)
        self.centerLayout.setSpacing(0)
        self.centerLayout.addWidget(self.stackedWidget, 1)
        self.widgetLayout.addLayout(self.centerLayout)

    def _build_pages(self) -> None:
        self.home_page = HomePage(self)
        self.resume_page = ResumePage(self)
        self.search_page = SearchPage(self)
        self.route_page = RoutePage(self)
        self.environment_page = EnvironmentPage(self)
        self.advanced_page = AdvancedPage(self)
        self.log_page = LogPage(self)

        for page, name in (
            (self.home_page, "homePage"),
            (self.resume_page, "resumePage"),
            (self.search_page, "searchPage"),
            (self.route_page, "routePage"),
            (self.environment_page, "environmentPage"),
            (self.advanced_page, "advancedPage"),
            (self.log_page, "logPage"),
        ):
            page.setObjectName(name)

        self.addSubInterface(self.home_page, FIF.HOME, "开始")
        self.addSubInterface(self.resume_page, FIF.HISTORY, "恢复对局")
        self.addSubInterface(self.search_page, FIF.SEARCH, "搜索与模型")
        self.addSubInterface(self.route_page, FIF.FIT_PAGE, "历史路线 UI")
        self.addSubInterface(self.environment_page, FIF.FOLDER, "环境路径")
        self.addSubInterface(self.advanced_page, FIF.DEVELOPER_TOOLS, "高级参数")
        self.addSubInterface(self.log_page, FIF.COMMAND_PROMPT, "运行日志", NavigationItemPosition.BOTTOM)
        self.pages = [
            self.home_page,
            self.resume_page,
            self.search_page,
            self.route_page,
            self.environment_page,
            self.advanced_page,
            self.log_page,
        ]
        self.page_map = {
            "home": self.home_page,
            "resume": self.resume_page,
            "search": self.search_page,
            "route": self.route_page,
            "environment": self.environment_page,
            "advanced": self.advanced_page,
            "log": self.log_page,
        }

    def _build_footer(self) -> None:
        self.footer = FooterBar(self)
        self.centerLayout.addWidget(self.footer)
        self.footer.startButton.clicked.connect(self.start_process)
        self.footer.stopButton.clicked.connect(self.stop_process)
        self.footer.resetButton.clicked.connect(self.reset_to_defaults)

    def _load_into_pages(self) -> None:
        for page in self.pages:
            page.load_fields(self.state)
        self.resume_page.refresh_recent_runs(select_current=True)
        self.environment_page.reload_game_fields()
        self.route_page.refresh_history()

    def _setup_process(self) -> None:
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.started.connect(self._on_process_started)
        self.process.readyReadStandardOutput.connect(self._on_process_output)
        self.process.finished.connect(self._on_process_finished)
        self.process.errorOccurred.connect(self._on_process_error)

    def _setup_timer(self) -> None:
        self._sync_timer = QTimer(self)
        self._sync_timer.setInterval(200)
        self._sync_timer.timeout.connect(self._on_sync_timer)
        self._sync_timer.start()

    # --------------------------------------------------------------- navigation
    def goto(self, key: str) -> None:
        page = self.page_map.get(key)
        if page is not None:
            self.switchTo(page)

    # ------------------------------------------------------------------- state
    def request_sync(self) -> None:
        if self._closing or self._sync_scheduled:
            return
        self._sync_scheduled = True
        QTimer.singleShot(0, self._scheduled_sync)

    def _scheduled_sync(self) -> None:
        self._sync_scheduled = False
        if not self._closing:
            self.sync_now(force=False)

    def _on_sync_timer(self) -> None:
        if not self._closing:
            self.sync_now(force=False)

    def sync_now(self, force: bool = False):
        state = dict(self.state)
        for page in self.pages:
            page.read_fields(state)
        signature = json.dumps(state, ensure_ascii=False, sort_keys=True)
        self.state = state
        if not force and signature == self._last_signature:
            return self.current_plan
        self._last_signature = signature
        # Keep the theme in sync if something other than the combo changed it.
        wanted_theme = str(state.get("theme", "light"))
        if wanted_theme != self._theme_value:
            self._apply_theme(wanted_theme)
        plan = core.build_launch(state)
        self.current_plan = plan
        self.log_page.set_command_text(core.format_command(plan))
        for page in self.pages:
            page.update_dynamic(state, plan)
        self._update_footer(state, plan)
        return plan

    def _summary_text(self, state: dict[str, Any]) -> str:
        mode = "Autoplay" if state.get("start_mode") == "autoplay" else "Your play"
        if state.get("resume_mode") == "run_dir":
            head = f"恢复运行目录（第 {state.get('resume_floor', 0)} 层）"
        elif state.get("resume_mode") == "save":
            head = "恢复存档文件"
        else:
            seed = str(state.get("seed", "")).strip().upper()
            if not seed:
                seed_long = str(state.get("seed_long", "")).strip()
                seed = f"数字 {seed_long}" if seed_long else "随机"
            head = f"A{state.get('ascension', 20)} · {seed} · {mode}"
        try:
            delay = f"{float(state.get('delay', 1.0)):g}"
        except (TypeError, ValueError):
            delay = str(state.get("delay", "?"))
        parts = [head, f"延迟 {delay}s", f"搜索 {state.get('search', 'off')}"]
        if seed_route := state.get("history_route_enabled"):
            parts.append("路线 UI 开" if seed_route else "路线 UI 关")
        else:
            parts.append("路线 UI 关")
        return "  ·  ".join(parts)

    def _update_footer(self, state: dict[str, Any], plan) -> None:
        self.footer.summaryLabel.setText(self._summary_text(state))
        if self._running:
            self.footer.statusLabel.setText("正在运行  ·  切换到“运行日志”查看实时输出")
            self.footer.statusLabel.setStyleSheet(f"color: {themed_text('default')};")
            self.footer.statusLabel.setToolTip("")
            return
        if plan.errors:
            text = plan.errors[0]
            self.footer.statusLabel.setText(
                "参数需要处理：" + (text if len(text) <= 92 else text[:90] + "…")
            )
            self.footer.statusLabel.setStyleSheet(f"color: {themed_text('danger')};")
            self.footer.statusLabel.setToolTip("\n".join("• " + e for e in plan.errors))
        elif plan.warnings:
            self.footer.statusLabel.setText("有提示 · " + plan.warnings[0])
            self.footer.statusLabel.setStyleSheet(f"color: {themed_text('warn')};")
            self.footer.statusLabel.setToolTip("\n".join("• " + w for w in plan.warnings))
        else:
            self.footer.statusLabel.setText("参数校验通过  ·  准备就绪")
            self.footer.statusLabel.setStyleSheet(f"color: {themed_text('default')};")
            self.footer.statusLabel.setToolTip("")

    def _apply_theme(self, value: str) -> None:
        value = value if value in ("light", "dark", "auto") else "light"
        if value == self._theme_value:
            return
        self._theme_value = value
        setTheme({"light": Theme.LIGHT, "dark": Theme.DARK, "auto": Theme.AUTO}[value])
        self.update()

    def _on_theme_selected(self, _index: int = 0) -> None:
        value = self.advanced_page.theme_combo.currentData() or "light"
        self.state["theme"] = value
        self._apply_theme(value)
        self.request_sync()

    def _set_running_ui(self, running: bool) -> None:
        self.footer.set_running(running)
        self.environment_page.auto_detect_button.setEnabled(not running)
        self.environment_page.save_paths_button.setEnabled(not running)
        self._update_footer(self.state, self.current_plan)

    def _startup_notices(self) -> None:
        if self._load_warning:
            self.notify("warning", "启动器配置提示", self._load_warning)
        plan = self.current_plan
        if plan.errors:
            self.notify("warning", "有参数需要处理", plan.errors[0])
        elif plan.warnings:
            self.notify("warning", "启动提示", plan.warnings[0])

    # -------------------------------------------------------------- notification
    def notify(self, kind: str, title: str, content: str) -> None:
        fn = getattr(InfoBar, kind, None)
        if fn is None:
            fn = InfoBar.info
        content = " ".join(content.split())
        if len(content) > 360:
            content = content[:357] + "…"
        fn(title=title, content=content, parent=self, duration=3800, position=InfoBarPosition.TOP_RIGHT)

    # ------------------------------------------------------------------- launch
    def _report_errors(self, errors: list[str], title: str = "无法启动") -> None:
        text = "\n".join("• " + error for error in errors[:10])
        if len(errors) > 10:
            text += f"\n… 还有 {len(errors) - 10} 项"
        self.log_page.append("\n[launcher] " + title + "\n" + text + "\n")
        box = MessageBox(title, text, self)
        box.exec()

    def start_process(self) -> None:
        if self._running or self.process.state() != QProcess.ProcessState.NotRunning:
            return
        self.sync_now(force=True)
        if not self.state.get("env_game_json"):
            values = self.environment_page.game_path_values()
            early_issues = core.environment_issues(values, self.state)
            if early_issues:
                self._report_errors(early_issues, "环境路径不完整")
                return
            try:
                save_errors = core.save_game_paths(values)
            except Exception as exc:  # noqa: BLE001
                self._report_errors([f"写入 game.json 失败：{exc}"], "无法保存路径")
                return
            if save_errors:
                self._report_errors(save_errors, "路径无法保存")
                return
            self.environment_page.reload_game_fields()
            self.sync_now(force=True)
        plan = self.current_plan
        if plan.errors:
            self._report_errors(plan.errors)
            return
        try:
            core.save_settings(self.state)
        except Exception as exc:  # noqa: BLE001
            self._report_errors([f"写入 launcher_config.json 失败：{exc}"], "无法保存启动器配置")
            return

        self._begin_log()
        command = core.command_line(plan)
        env = QProcessEnvironment.systemEnvironment()
        for key, value in plan.env.items():
            env.insert(key, value)
        self.process.setProcessEnvironment(env)
        self.process.setWorkingDirectory(str(PROJECT_ROOT))
        self.process.setProgram(command[0])
        self.process.setArguments(command[1:])
        self._running = True
        self._stopping = False
        self._set_running_ui(True)
        self.goto("log")
        self.process.start()

    def _begin_log(self) -> None:
        if self._log_handle is not None:
            try:
                self._log_handle.close()
            except Exception:
                pass
            self._log_handle = None
        core.LOG_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = core.LOG_DIR / f"launch-{stamp}.log"
        suffix = 1
        while path.exists():
            path = core.LOG_DIR / f"launch-{stamp}-{suffix}.log"
            suffix += 1
        self._last_log_path = path
        try:
            self._log_handle = path.open("w", encoding="utf-8", newline="\n")
        except Exception:
            self._log_handle = None
        self.log_page.clear_output()
        header = (
            f"===== Apotheosis 启动 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} =====\n"
            f"{core.format_command(self.current_plan)}\n\n"
            f"日志文件：{path}\n\n"
        )
        self._append_log(header)

    def _append_log(self, text: str) -> None:
        if not text:
            return
        self.log_page.append(text)
        if self._log_handle is not None:
            try:
                self._log_handle.write(text)
                self._log_handle.flush()
            except Exception:
                pass

    def _on_process_started(self) -> None:
        self._append_log("[launcher] 进程已启动，正在加载游戏与模组…\n")
        self._update_footer(self.state, self.current_plan)

    def _on_process_output(self) -> None:
        data = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        self._append_log(data)

    def _on_process_error(self, error) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self._append_log(
                f"\n[launcher] 无法启动进程：{self.process.errorString()}\n"
            )
            self._running = False
            self._stopping = False
            self._close_log_file()
            self._set_running_ui(False)
            self.notify("error", "启动失败", self.process.errorString())

    def _on_process_finished(self, exit_code: int, exit_status) -> None:
        data = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        self._append_log(data)
        elapsed = ""
        self._append_log(f"\n[launcher] 进程结束：退出码 {exit_code}，退出状态 {exit_status.name}。{elapsed}\n")
        was_stopping = self._stopping
        self._running = False
        self._stopping = False
        self._close_log_file()
        self._set_running_ui(False)
        if was_stopping:
            self.notify("warning", "已停止", "启动器已强制结束本次进程树；下一次启动会重新读取配置。")
        elif exit_code == 0 and exit_status == QProcess.ExitStatus.NormalExit:
            self.notify("success", "运行结束", "sts_bridge.play 正常退出，日志已保存到 launcher_logs。")
        else:
            self.notify("warning", "运行结束", f"退出码 {exit_code}；请查看“运行日志”中的最后输出。")
        self.sync_now(force=True)

    def _close_log_file(self) -> None:
        if self._log_handle is not None:
            try:
                self._log_handle.close()
            except Exception:
                pass
            self._log_handle = None

    def stop_process(self) -> None:
        if not self._running or self.process.state() == QProcess.ProcessState.NotRunning:
            return
        self._stopping = True
        pid = int(self.process.processId())
        self._append_log("\n[launcher] 正在停止进程树（taskkill /T /F）…\n")
        if pid <= 0:
            self.process.kill()
            return
        creationflags = 0x08000000 if os.name == "nt" else 0
        try:
            subprocess.Popen(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creationflags,
            )
        except Exception:
            self.process.kill()

    def reset_to_defaults(self) -> None:
        if self._running:
            self.notify("warning", "正在运行", "请先停止当前对局，再恢复默认参数。")
            return
        box = MessageBox(
            "恢复默认参数",
            "这会重置所有启动参数（搜索、恢复、路线 UI 开关与高级选项），"
            "但不会修改 game.json 或环境路径。",
            self,
        )
        if not box.exec():
            return
        self.state = core.default_settings()
        for page in self.pages:
            page.load_fields(self.state)
        self._last_signature = None
        self.sync_now(force=True)
        try:
            core.save_settings(self.state)
        except Exception:
            pass
        self.notify("success", "已恢复默认", "启动参数已重置；game.json 保持原样。")

    # --------------------------------------------------------------------- close
    def closeEvent(self, event) -> None:
        if self._running or self.process.state() != QProcess.ProcessState.NotRunning:
            event.ignore()
            self.notify("warning", "正在运行", "请先点击“停止”结束当前对局，再关闭启动器。")
            return
        self._closing = True
        try:
            self.sync_now(force=False)
            core.save_settings(self.state)
        except Exception:
            pass
        finally:
            self._close_log_file()
        event.accept()


def _write_error_log() -> None:
    try:
        core.LOG_DIR.mkdir(parents=True, exist_ok=True)
        path = core.LOG_DIR / "launcher-errors.log"
        with path.open("a", encoding="utf-8") as fh:
            fh.write(f"\n===== {datetime.now().isoformat(timespec='seconds')} =====\n")
            fh.write(traceback.format_exc())
            fh.write("\n")
    except Exception:
        pass


def main() -> int:
    from PyQt6.QtWidgets import QApplication as _QApplication

    app = _QApplication(sys.argv)
    app.setApplicationName("Apotheosis Launcher")
    app.setApplicationDisplayName("Apotheosis 启动器")
    app.setOrganizationName("Apotheosis")
    try:
        window = ApotheosisWindow()
        window.show()
    except Exception:
        _write_error_log()
        from PyQt6.QtWidgets import QMessageBox

        QMessageBox.critical(
            None,
            "Apotheosis 启动器无法打开",
            "启动器遇到错误，详情已写入 launcher_logs/launcher-errors.log。\n\n"
            + traceback.format_exc()[-1800:],
        )
        return 1
    return app.exec()
