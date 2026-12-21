"""Keep a copied project launchable on another computer.

The project is often copied from one Windows machine to another, so the game paths
in ``game.json`` and the absolute base path of a Python virtualenv from the old
machine no longer work.  The launchers use the bundled Python in ``runtime/``;
this module fixes the remaining game configuration before a launch.

If ``game.json`` is missing, malformed, or names files that are not on this
computer, the launcher says so and asks for the game's installation folder.  It
first offers a folder discovered from Steam/GOG, if one was found.  The
Steam/GOG workshop folders (and the game's own ``mods/``) are then searched for
the three ModTheSpire/BaseMod/CommunicationMod jars; if they are missing too,
the folder holding them is asked for.  Only after finding everything is
``game.json`` written again.  A valid configuration is left untouched and no
prompt is shown.

The module uses the standard library only.  It is called from
``sts_bridge.launch`` and ``sts_bridge.run_history`` rather than from a .cmd
wrapper, so direct Python launches get the same repair.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from typing import Callable

from . import gamedir

Read = Callable[[str], str]
Write = Callable[[str], None]


def _setup_game(root: Path):
    """The checkout's setup_game.py, whose game/mod discovery helpers this reuses."""
    path = root / "setup_game.py"
    if not path.is_file():
        raise FileNotFoundError(f"missing {path}")
    name = "_selfsts_setup_game"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, module)
    spec.loader.exec_module(module)
    return module


def _config_path(root: Path) -> Path:
    named = os.environ.get("SELFSTS_GAME_JSON")
    return Path(named).expanduser().absolute() if named else root / gamedir.GAME_JSON


def _inspect(config_path: Path):
    """(files, missing game files, missing project files, a problem) for config_path."""
    if not config_path.is_file():
        return None, [], [], f"找不到配置文件：{config_path}"
    try:
        files = gamedir.read_game_json(config_path)
    except SystemExit as error:
        return None, [], [], str(error)
    game_files = [
        ("游戏 desktop-1.0.jar", files.game_jar),
        ("游戏自带 Java", files.java),
        ("ModTheSpire.jar", files.modthespire),
        ("BaseMod.jar", files.basemod),
        ("CommunicationMod.jar", files.communicationmod),
    ]
    missing = [(label, path) for label, path in game_files if not path.is_file()]
    project_missing = [
        (label, path) for label, path in (("桥接模组", files.bridge_mod), ("启动器", files.launcher))
        if not path.is_file()
    ]
    return files, missing, project_missing, None


def _ask(prompt: str, default: str | None, read: Read, write: Write) -> str | None:
    """A path answer, default when blank, or None when cancelled/end of input."""
    try:
        line = read(prompt)
    except EOFError:
        if default is not None:
            write(f"未检测到交互输入，使用默认目录：{default}")
            return default
        write("未检测到交互输入；请从终端运行，或先运行 setup_game.py --game GAME_DIR。")
        return None
    except KeyboardInterrupt:
        write("\n已取消。")
        return None
    line = line.strip()
    if not line:
        if default is not None:
            return default
        write("未输入路径；请输入路径，或输入 q 取消。")
        return ""
    if line.lower() in ("q", "quit", "exit", "取消"):
        return None
    if len(line) >= 2 and line[0] == line[-1] and line[0] in ('"', "'"):
        line = line[1:-1]
    return line.strip()


def _extend_path(text: str) -> Path:
    return Path(os.path.expandvars(os.path.expanduser(text.strip()))).expanduser()


def _resolve_game(sg, raw: str) -> tuple[Path | None, str | None]:
    """The game folder for an entered path, or (None, why not)."""
    path = _extend_path(raw)
    if path.is_file():
        path = path.parent
    # A whole Steam library or its steamapps folder is a common paste too.
    candidates = [path, path / "SlayTheSpire", path / "common" / "SlayTheSpire",
                  path / "steamapps" / "common" / "SlayTheSpire"]
    seen = set()
    for candidate in candidates:
        key = os.path.normcase(str(candidate))
        if key in seen:
            continue
        seen.add(key)
        game = sg.game_folder(candidate)
        if game is None:
            continue
        if not sg.game_java(game).is_file():
            return None, f"找到 {game}，但缺少游戏自带的 jre\\bin\\java.exe"
        return game, None
    return None, f"在 {path} 没有找到 desktop-1.0.jar"


def _mod_dirs(sg, game: Path, extra: list[Path]) -> list[Path]:
    """Places to look for the three external mods for this particular game."""
    dirs: list[Path] = []

    def add(path: Path) -> None:
        key = os.path.normcase(os.path.abspath(str(path)))
        if key not in {os.path.normcase(os.path.abspath(str(p))) for p in dirs}:
            dirs.append(path)

    # Infer the Steam library from the game path even when the registry still names
    # another library (an external drive, a library moved with the game, ...).
    if game.parent.name.lower() == "common":
        add(game.parent.parent / "workshop" / "content" / sg.STS_APP_ID)
    for steamapps in sg.steam_libraries():
        add(steamapps / "workshop" / "content" / sg.STS_APP_ID)
    add(game / "mods")
    add(game)
    for path in extra:
        add(path)
    return dirs


def _input_dirs(raw: str) -> list[Path]:
    """Likely mod search roots from one entered folder (workshop, steamapps, mods, ...)."""
    path = _extend_path(raw)
    if path.is_file():
        path = path.parent
    out: list[Path] = []
    name = path.name.lower()
    out.append(path)
    if name == "steamapps":
        out.append(path / "workshop" / "content" / "646570")
    elif name == "workshop":
        out.append(path / "content" / "646570")
    elif name == "content":
        out.append(path / "646570")
    elif name == "common":
        out.extend([path / "SlayTheSpire" / "mods", path / "SlayTheSpire"])
    elif name == "slaythespire":
        out.append(path / "mods")
    return out


def ensure_game_config(*, root: Path | None = None, read: Read = input, write: Write = print) -> bool:
    """Make ``game.json`` usable on this computer, prompting for paths when needed.

    Returns True when a valid config is present/written and False when the user
    cancelled, told EOF without a usable path, or required project files are
    missing.  A valid config is not modified.
    """
    root = (root or gamedir.repo_root()).resolve()
    config_path = _config_path(root)
    files, missing, project_missing, problem = _inspect(config_path)

    if problem is None and not missing and not project_missing:
        return True
    if problem is None and not missing and project_missing:
        write("游戏配置中的游戏路径正常，但项目文件不完整：")
        for label, path in project_missing:
            write(f"  - {label}：{path}")
        write("请完整复制整个项目文件夹（包含 mod\\SelfStsBridge.jar 和 mod\\SelfStsLaunch.jar）。")
        return False

    write("检测到当前电脑上的游戏路径与 game.json 不一致（项目可能从另一台电脑迁移过来）。")
    if problem:
        write(f"  - {problem}")
    for label, path in missing:
        write(f"  - 找不到{label}：{path}")

    try:
        sg = _setup_game(root)
    except Exception as error:  # noqa: BLE001 - a broken setup tool must not throw a traceback at the player
        write(f"无法读取项目自带的 setup_game.py：{error}")
        return False

    # A still-valid old game folder is the best default when only a mod path went stale.
    old_game = None
    if files is not None and files.game_jar.is_file():
        old_game = files.game_jar.parent
    detected = None
    try:
        write("正在自动查找本机的《杀戮尖塔》...")
        detected = sg.find_game(sg.steam_libraries())
    except Exception as error:  # noqa: BLE001
        write(f"自动查找没有成功：{error}")
    if detected is not None:
        write(f"检测到游戏目录：{detected}")

    default_game = old_game or detected
    game: Path | None = None
    while game is None:
        if default_game is not None:
            prompt = ("请确认或输入游戏安装目录（包含 desktop-1.0.jar；直接回车使用上面的目录，"
                      "输入 q 取消）：")
        else:
            prompt = "请输入《杀戮尖塔》安装目录（包含 desktop-1.0.jar；输入 q 取消）："
        answer = _ask(prompt, str(default_game) if default_game is not None else None, read, write)
        if answer is None:
            write("已取消，未修改配置。")
            return False
        if answer == "":
            continue
        resolved, why = _resolve_game(sg, answer)
        if resolved is None:
            write(f"{why}，请重新输入。")
            continue
        game = resolved

    write(f"使用游戏目录：{game}")
    extra: list[Path] = []
    search = _mod_dirs(sg, game, extra)
    mods = sg.find_mods(search)
    missing_names = [sg.MODS[key] for key in sg.MODS if key not in mods]
    if missing_names:
        write("在常见位置没有找到这些模组：" + "、".join(missing_names))
        write("请在 Steam 创意工坊目录或游戏的 mods 文件夹中查找，或者把模组 jar 放到项目的 mods 文件夹。")
        while missing_names:
            answer = _ask("请输入包含 ModTheSpire.jar / BaseMod.jar / CommunicationMod.jar 的文件夹"
                          "（例如 Steam 的 workshop\\content\\646570 或游戏的 mods；q 取消）：",
                          None, read, write)
            if answer is None:
                write("已取消，未修改配置。")
                return False
            if answer == "":
                continue
            extra.extend(_input_dirs(answer))
            search = _mod_dirs(sg, game, extra)
            mods = sg.find_mods(search)
            missing_names = [sg.MODS[key] for key in sg.MODS if key not in mods]
            if missing_names:
                write("这个目录仍缺少：" + "、".join(missing_names))
    found = {
        "game_jar": game / "desktop-1.0.jar",
        "java": sg.game_java(game),
        "modthespire": mods["mts"],
        "basemod": mods["basemod"],
        "communicationmod": mods["commod"],
    }
    rngfix = sg.find_jar(search, sg.RNG_FIX)
    if rngfix is not None:
        found["rngfix"] = rngfix
    if config_path.parent.resolve() != root.resolve():
        # An SELFSTS_GAME_JSON outside the project has no project-relative defaults.
        found.update({"bridge_mod": root / "mod" / "SelfStsBridge.jar",
                      "launcher": root / "mod" / "SelfStsLaunch.jar",
                      "game_dir": root / "bridge-game"})
    try:
        gamedir.write_game_json(config_path, found)
    except (OSError, SystemExit) as error:
        write(f"无法写入 {config_path}：{error}")
        return False
    write(f"已写入 {config_path}。之后在这台电脑上会直接使用它。")
    return True


def main() -> int:
    return 0 if ensure_game_config() else 2


if __name__ == "__main__":
    raise SystemExit(main())
