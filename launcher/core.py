"""Pure command/environment logic for the Apotheosis launcher.

This module has no Qt dependency: the GUI, tests and a future CLI can all use
the same builders.  It follows the real ``sts_bridge.launch`` parser (the
PyQt launcher runs ``sts_bridge.play`` which adds --policy net, --ascension 20
and a random seed unless they are supplied).
"""

from __future__ import annotations

import copy
import json
import os
import random
import re
import string
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PYTHON_DIR = PROJECT_ROOT / "python"
RUNTIME_PYTHON = PROJECT_ROOT / "runtime" / "python" / "python.exe"
RUNTIME_PYTHONW = PROJECT_ROOT / "runtime" / "python" / "pythonw.exe"
SETTINGS_PATH = PROJECT_ROOT / "launcher_config.json"
GAME_JSON = PROJECT_ROOT / "game.json"
LOG_DIR = PROJECT_ROOT / "launcher_logs"

if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

REQUIRED_GAME_KEYS = ("game_jar", "java", "modthespire", "basemod", "communicationmod")
OPTIONAL_GAME_KEYS = ("bridge_mod", "launcher", "game_dir", "rngfix")
GAME_PATH_KEYS = REQUIRED_GAME_KEYS + OPTIONAL_GAME_KEYS
SEARCH_CHECKPOINTS = ("pi3c10.pt", "Wp3c10.pt", "vp_c10.pt")
SEED_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _defaults() -> dict[str, Any]:
    return {
        # ---- main page ----
        "ascension": 20,
        "seed": "",
        "seed_long": "",
        "start_mode": "advise",          # advise | autoplay
        "delay": 1.0,
        "pause": 0.0,
        "window": "",
        "window_custom": "",
        "fps": "",
        "act_scope": "full",             # full | act1 | act3
        # ---- search ----
        "search": "off",
        "search_device": "auto",
        "search_k": "",
        "search_beta": "",
        "search_macro_beta": "",
        "search_max_plies": "",
        "search_macro_max_plies": "",
        "search_combat_k": "",
        "search_horizon_turns": "",
        "search_procs": "",
        "search_seed": "",
        "search_recipe": "",
        "search_torch_dir": "",
        "search_python": "",
        # ---- resume ----
        "resume_mode": "none",           # none | run_dir | save
        "resume_dir": "",
        "resume_save": "",
        "resume_floor": 0,
        "after_fight": False,
        # ---- route UI ----
        "history_route_enabled": False,
        "history_route": "",
        # ---- advanced launch options ----
        "mode": "shadow",
        "policy": "net",
        "actions": "",
        "model": "",
        "policy_seed": 0,
        "character": "",
        "name": "bridge",
        "timeout": "",
        "keep_open": False,
        "verbose_game_log": False,
        "turn_on_screen_shake": False,
        "check_jar": True,
        "summary": True,
        "hud": False,
        "open_portal": True,
        "rng_fix": "auto",               # auto | on | off
        "take_free_kills": True,
        "predict_mode": "default",       # default | on | off | auto
        "w_model": "",
        "v_model": "",
        "advisor": True,
        "recover": "auto",               # auto | on | off
        "refusal_resync": "auto",        # auto | on | off
        "skip_controller_input": False,  # opt-in DirectInput-crash compatibility workaround
        "recover_check": 0,
        "recover_adopt_every": 0,
        "recover_check_polls": "",
        "hud_procs": 4,
        # ---- environment ----
        "language": "ZHS",
        "runtime_python": "",
        "env_game_json": "",
        "env_game_dir": "",
        "env_mod_jar": "",
        "env_launch_jar": "",
        # ---- appearance ----
        "theme": "dark",
    }


DEFAULTS: dict[str, Any] = _defaults()


def default_settings() -> dict[str, Any]:
    return copy.deepcopy(DEFAULTS)


def _same_kind(default: Any, value: Any) -> bool:
    if isinstance(default, bool):
        return isinstance(value, bool)
    if isinstance(default, int):
        return isinstance(value, int) and not isinstance(value, bool)
    if isinstance(default, float):
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, type(default))


def load_settings(path: Path | None = None) -> tuple[dict[str, Any], str | None]:
    """Read launcher_config.json, returning defaults for missing/invalid keys."""

    path = path or SETTINGS_PATH
    state = default_settings()
    warning = None
    if not path.exists():
        return state, warning
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - a broken prefs file must not stop the GUI
        return state, f"无法读取启动器配置（使用默认值）：{exc}"
    if not isinstance(raw, dict):
        return state, "启动器配置不是 JSON 对象，使用默认值"
    for key, value in raw.items():
        if key in state and _same_kind(DEFAULTS[key], value):
            state[key] = value
        elif key in state:
            warning = f"忽略类型不正确的配置项：{key}"
    return state, warning


def save_settings(state: dict[str, Any], path: Path | None = None) -> None:
    path = path or SETTINGS_PATH
    merged = default_settings()
    for key in DEFAULTS:
        if key in state and _same_kind(DEFAULTS[key], state[key]):
            merged[key] = state[key]
    payload = json.dumps(merged, ensure_ascii=False, indent=2) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(payload)
        os.replace(temp_name, path)
    finally:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass


def random_seed() -> str:
    """A fresh game-style seed string (12 characters)."""

    return "".join(random.SystemRandom().choice(SEED_ALPHABET) for _ in range(12))


def resolve_path(value: str | Path, root: Path = PROJECT_ROOT) -> Path:
    """Expand a user-typed path and anchor relative paths at the project root."""

    text = str(value).strip().strip('"')
    text = os.path.expandvars(os.path.expanduser(text))
    path = Path(text)
    if not path.is_absolute():
        path = root / path
    return path


def _clean(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


# ---------------------------------------------------------------------------
# game.json
# ---------------------------------------------------------------------------


def read_game_json(path: Path | None = None) -> dict[str, Any]:
    path = path or GAME_JSON
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def default_optional_game_paths(root: Path = PROJECT_ROOT) -> dict[str, str]:
    return {
        "bridge_mod": str(root / "mod" / "SelfStsBridge.jar"),
        "launcher": str(root / "mod" / "SelfStsLaunch.jar"),
        "game_dir": str(root / "bridge-game"),
        "rngfix": "",
    }


def game_paths_for_ui(root: Path = PROJECT_ROOT) -> dict[str, str]:
    """Current game.json values with the project's defaults filled in."""

    raw = read_game_json(root / "game.json")
    defaults = default_optional_game_paths(root)
    return {key: _clean(raw.get(key) or defaults.get(key, "")) for key in GAME_PATH_KEYS}


def save_game_paths(values: dict[str, str], root: Path = PROJECT_ROOT) -> list[str]:
    """Write known game.json keys; returns validation errors (still writes).

    Empty optional values mean "use the project default" and are omitted.
    """

    errors: list[str] = []
    payload: dict[str, str] = {}
    for key in GAME_PATH_KEYS:
        text = _clean(values.get(key, ""))
        if not text:
            if key in REQUIRED_GAME_KEYS:
                errors.append(f"{key} 不能为空")
            continue
        path = resolve_path(text, root)
        payload[key] = str(path)
    path = root / "game.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return errors


def environment_issues(paths: dict[str, str], state: dict[str, Any] | None = None,
                       root: Path = PROJECT_ROOT) -> list[str]:
    """Missing/invalid game paths visible to the launcher."""

    issues: list[str] = []
    for key in REQUIRED_GAME_KEYS:
        value = _clean(paths.get(key, ""))
        if not value:
            issues.append(f"缺少路径：{key}")
        elif not resolve_path(value, root).exists():
            issues.append(f"找不到 {key}：{value}")
    for key in ("bridge_mod", "launcher"):
        value = _clean(paths.get(key, ""))
        if value and not resolve_path(value, root).exists():
            issues.append(f"找不到 {key}：{value}")
    if state and state.get("rng_fix") == "on":
        value = _clean(paths.get("rngfix", ""))
        if not value:
            issues.append("已启用 RNG Fix，但 game.json 里没有 rngfix（rngFix.jar）")
        elif not resolve_path(value, root).exists():
            issues.append(f"找不到 rngfix：{value}")
    return issues


def auto_detect_game(root: Path = PROJECT_ROOT, python: Path = RUNTIME_PYTHON,
                     timeout: float = 90.0) -> tuple[int, str]:
    """Run project's setup_game.py; returns (exit_code, combined output)."""

    flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
    try:
        done = subprocess.run(
            [str(python), "-I", "-X", "utf8", str(root / "setup_game.py")],
            cwd=str(root),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=flags,
        )
        return done.returncode, done.stdout or ""
    except Exception as exc:  # noqa: BLE001 - report in GUI
        return 1, f"{type(exc).__name__}: {exc}"


# ---------------------------------------------------------------------------
# Search / path status
# ---------------------------------------------------------------------------


def search_file_paths(state: dict[str, Any], root: Path = PROJECT_ROOT) -> dict[str, Path]:
    """The effective full-search files from CLI flags/defaults."""

    torch_dir = (
        resolve_path(_clean(state.get("search_torch_dir")), root)
        if _clean(state.get("search_torch_dir"))
        else root / "models" / "torch"
    )
    recipe = (
        resolve_path(_clean(state.get("search_recipe")), root)
        if _clean(state.get("search_recipe"))
        else torch_dir / "recipe_full.json"
    )
    python = (
        resolve_path(_clean(state.get("search_python")), root)
        if _clean(state.get("search_python"))
        else root / ".venv-torch" / "Scripts" / "python.exe"
    )
    return {
        "torch_dir": torch_dir,
        "recipe": recipe,
        "python": python,
        **{name: torch_dir / name for name in SEARCH_CHECKPOINTS},
    }


def full_search_issues(state: dict[str, Any], root: Path = PROJECT_ROOT) -> list[str]:
    """What is missing for --search full (empty list: all present)."""

    files = search_file_paths(state, root)
    missing: list[str] = []
    if not files["python"].is_file():
        missing.append(f"Torch Python：{files['python']}")
    for key in ("recipe", *SEARCH_CHECKPOINTS):
        if not files[key].is_file():
            missing.append(f"{key}：{files[key]}")
    return missing


def search_status(state: dict[str, Any], root: Path = PROJECT_ROOT) -> tuple[str, str]:
    """A short (state, detail) pair for GUI status cards."""

    value = _clean(state.get("search", "off")).lower()
    if not value or value == "off":
        return "关闭", "只使用网络策略，不做前瞻搜索"
    if value == "full":
        missing = full_search_issues(state, root)
        if missing:
            return "Full 搜索 · 缺少依赖", "；".join(missing[:3])
        return "Full 搜索 · 就绪", "PyTorch 检查点与 Torch Python 已找到"
    return "NumPy 搜索", f"search = {state.get('search')}（不依赖 PyTorch）"


# ---------------------------------------------------------------------------
# Launch command
# ---------------------------------------------------------------------------


@dataclass
class LaunchPlan:
    args: list[str] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    python: str = ""


def _int_text(errors: list[str], label: str, value: Any, minimum: int | None = None,
              maximum: int | None = None, optional: bool = False) -> int | None:
    text = _clean(value)
    if not text:
        if not optional:
            errors.append(f"{label} 需要填写整数")
        return None
    try:
        number = int(text)
    except (TypeError, ValueError):
        errors.append(f"{label} 需要填写整数：{text!r}")
        return None
    if (minimum is not None and number < minimum) or (maximum is not None and number > maximum):
        errors.append(f"{label} 超出范围：{number}")
        return None
    return number


def _float_text(errors: list[str], label: str, value: Any, minimum: float | None = None,
                maximum: float | None = None, optional: bool = False) -> float | None:
    text = _clean(value)
    if not text:
        if not optional:
            errors.append(f"{label} 需要填写数字")
        return None
    try:
        number = float(text)
    except (TypeError, ValueError):
        errors.append(f"{label} 需要填写数字：{text!r}")
        return None
    if (minimum is not None and number < minimum) or (maximum is not None and number > maximum):
        errors.append(f"{label} 超出范围：{number}")
        return None
    return number


def _tri_bool(errors: list[str], label: str, value: Any) -> str:
    text = _clean(value).lower() or "auto"
    if text not in ("auto", "on", "off"):
        errors.append(f"{label} 的取值无效：{value!r}")
        return "auto"
    return text


def _validate_seed(seed: str) -> str | None:
    if not seed:
        return None
    try:
        from sts_bridge import seeds

        seeds.get_long(seed)
    except Exception as exc:  # noqa: BLE001 - report project's own validation
        return f"无效的种子字符串 {seed!r}：{exc}"
    if any(ch.isspace() for ch in seed):
        return f"种子字符串里不能有空白：{seed!r}"
    return None


def read_history_record(path: str | Path):
    """Return run_history.HistoricalRun for a .run file, or None."""

    try:
        from sts_bridge import run_history

        return run_history.read_run(Path(path))
    except Exception:
        return None


def validate_window(text: str) -> str | None:
    if not text:
        return None
    if text.lower() == "default":
        return None
    m = re.fullmatch(r"\s*(\d+)\s*[xX×]\s*(\d+)\s*", text)
    if not m:
        return "窗口大小应像 1600x900（宽x高），或 default"
    w, h = int(m.group(1)), int(m.group(2))
    if w < 800 or w % 16 or h % 9 or w // 16 != h // 9:
        return f"窗口 {w}x{h} 不是至少 800x450 的 16:9 尺寸"
    return None


def build_launch(state: dict[str, Any] | None = None,
                 root: Path = PROJECT_ROOT) -> LaunchPlan:
    """Turn launcher state into arguments for ``sts_bridge.play`` plus env."""

    s = default_settings()
    s.update(state or {})
    errors: list[str] = []
    warnings: list[str] = []
    args: list[str] = []

    def txt(key: str) -> str:
        return _clean(s.get(key, ""))

    resume_mode = txt("resume_mode") or "none"
    resuming = resume_mode != "none"
    if resume_mode not in ("none", "run_dir", "save"):
        errors.append(f"恢复方式无效：{resume_mode!r}")
        resume_mode, resuming = "none", False

    # ---- launch policy / run kind ----
    mode = txt("mode") or "shadow"
    if mode not in ("log", "shadow"):
        errors.append(f"启动模式无效：{mode!r}")
    elif mode != "shadow":
        args += ["--mode", mode]

    policy = txt("policy") or "net"
    if policy not in ("random", "biased", "net", "replay"):
        errors.append(f"策略无效：{policy!r}")
    elif policy != "net":
        args += ["--policy", policy]
        warnings.append(f"当前策略为 {policy}，不是默认的神经网络策略。")

    actions = txt("actions")
    if actions:
        args += ["--actions", actions]
    model = txt("model")
    if model:
        args += ["--model", model]
    if model and policy == "net":
        path = resolve_path(model, root)
        if not (path.exists() or Path(str(path) + ".json").exists()):
            errors.append(f"找不到模型导出：{model}")
    policy_seed = _int_text(errors, "策略随机种子", s.get("policy_seed", 0), optional=False)
    if policy_seed not in (None, 0):
        args += ["--policy-seed", str(policy_seed)]
    character = txt("character").lower()
    if character:
        if character not in ("ironclad", "silent", "defect", "watcher"):
            errors.append(f"角色无效：{character!r}")
        else:
            args += ["--character", character]
        if policy == "net" and character != "ironclad":
            errors.append("默认神经网络只支持铁甲战士（ironclad）；请改用 ironclad 或非 net 策略")

    # ---- new run / seed / ascension ----
    seed = txt("seed").upper()
    seed_long = txt("seed_long")
    chosen_seed_string = ""
    if not resuming:
        if seed and seed_long:
            errors.append("不能同时填写种子字符串和数字种子（--seed 与 --seed-long 互斥）")
        if seed:
            problem = _validate_seed(seed)
            if problem:
                errors.append(problem)
            else:
                args += ["--seed", seed]
                chosen_seed_string = seed
        elif seed_long:
            number = _int_text(errors, "数字种子", seed_long, -2**63, 2**63 - 1)
            if number is not None:
                args += ["--seed-long", str(number)]
                try:
                    from sts_bridge import seeds

                    chosen_seed_string = seeds.get_string(number)
                except Exception:
                    chosen_seed_string = ""
        ascension = _int_text(errors, "进阶等级", s.get("ascension", 20), 0, 20)
        if ascension is not None:
            args += ["--ascension", str(ascension)]
    else:
        # Seed/ascension/act flags are ignored by the game when resuming.
        if seed or seed_long:
            warnings.append("恢复存档时，界面里的种子与进阶不参与启动（由存档决定）。")

    # ---- resume ----
    if resume_mode == "run_dir":
        run_dir = txt("resume_dir")
        if not run_dir:
            errors.append("请选择要恢复的运行目录（--resume RUN_DIR）")
        else:
            path = resolve_path(run_dir, root)
            if not path.is_dir():
                errors.append(f"找不到恢复运行目录：{run_dir}")
            args += ["--resume", str(path)]
        floor = _int_text(errors, "恢复楼层", s.get("resume_floor", 0), 0, 10000)
        if floor is not None:
            args += ["--floor", str(floor)]
        if s.get("after_fight"):
            args += ["--after-fight"]
        if mode != "shadow":
            errors.append("恢复存档要求启动模式为 shadow（不能使用 log 模式）")
        if policy == "replay":
            errors.append("恢复存档不支持 --policy replay（请用 net 或 random）")
    elif resume_mode == "save":
        save_file = txt("resume_save")
        if not save_file:
            errors.append("请选择要恢复的存档文件（--resume-save FILE）")
        else:
            path = resolve_path(save_file, root)
            if not path.is_file():
                errors.append(f"找不到存档文件：{save_file}")
            args += ["--resume-save", str(path)]
        # after_fight belongs to --resume RUN_DIR only; it is ignored for --resume-save
        # (the save itself already stands at a specific moment).
        if mode != "shadow":
            errors.append("恢复存档要求启动模式为 shadow（不能使用 log 模式）")
        if policy == "replay":
            errors.append("恢复存档不支持 --policy replay（请用 net 或 random）")

    name = txt("name")
    if name:
        args += ["--name", name]

    # ---- act scope ----
    scope = txt("act_scope") or "full"
    if scope not in ("full", "act1", "act3"):
        errors.append(f"流程范围无效：{scope!r}")
    elif not resuming:
        if scope == "act1":
            args += ["--act1"]
        elif scope == "act3":
            args += ["--act3-only"]
        else:
            args.append("--full-run")
    elif scope != "full":
        warnings.append("恢复存档时由存档决定流程，界面里的流程范围不参与启动。")

    timeout = _float_text(errors, "超时时间", s.get("timeout", ""), 0, None, optional=True)
    if timeout is not None:
        args += ["--timeout", f"{timeout:g}"]
    if s.get("keep_open"):
        args.append("--keep-open")
    if s.get("verbose_game_log"):
        args.append("--verbose-game-log")
    if s.get("turn_on_screen_shake"):
        args.append("--turn-on-screen-shake")
    if not s.get("check_jar", True):
        args.append("--no-check-jar")

    # ---- pacing / display ----
    pause = _float_text(errors, "画面停留时间", s.get("pause", 0), 0, None)
    if pause is not None and pause > 0:
        args += ["--pause", f"{pause:g}"]
    delay = _float_text(errors, "操作延迟", s.get("delay", 1.0), 0, None)
    if delay is not None:
        args += ["--delay", f"{delay:g}"]
    # A typed custom size wins over the preset combo (the line edit is optional).
    window = (txt("window_custom") or txt("window")).strip().replace("×", "x")
    if window:
        problem = validate_window(window)
        if problem:
            errors.append(problem)
        else:
            args += ["--window", window.lower() if window.lower() == "default" else window]
    fps = _int_text(errors, "FPS", s.get("fps", ""), 1, 1000, optional=True)
    if fps is not None:
        args += ["--fps", str(fps)]

    # ---- transcript / overlay / optional game features ----
    args.append("--summary" if s.get("summary", True) else "--no-summary")
    args.append("--hud" if s.get("hud") else "--no-hud")
    args.append("--open-portal" if s.get("open_portal", True) else "--no-open-portal")
    args.append("--take-free-kills" if s.get("take_free_kills", True) else "--no-take-free-kills")
    rng_fix = _tri_bool(errors, "RNG Fix", s.get("rng_fix", "auto"))
    if rng_fix == "on":
        args.append("--rng-fix")
    elif rng_fix == "off":
        args.append("--no-rng-fix")

    # ---- search ----
    search = txt("search") or "off"
    try:
        from sts_bridge.launch import search_spec

        search = search_spec(search)
    except Exception as exc:  # noqa: BLE001 - mirror the CLI's validation
        errors.append(f"搜索模式无效：{search!r}（{exc}）")
    else:
        args += ["--search", search]
    for key, flag in (
        ("search_k", "--search-k"),
        ("search_max_plies", "--search-max-plies"),
        ("search_macro_max_plies", "--search-macro-max-plies"),
        ("search_combat_k", "--search-combat-k"),
        ("search_horizon_turns", "--search-horizon-turns"),
        ("search_procs", "--search-procs"),
        ("search_seed", "--search-seed"),
    ):
        number = _int_text(errors, flag, s.get(key, ""), 0, None, optional=True)
        if number is not None:
            args += [flag, str(number)]
    for key, flag in (
        ("search_beta", "--search-beta"),
        ("search_macro_beta", "--search-macro-beta"),
    ):
        number = _float_text(errors, flag, s.get(key, ""), 0, None, optional=True)
        if number is not None:
            args += [flag, f"{number:g}"]
    for key, flag in (
        ("search_recipe", "--search-recipe"),
        ("search_torch_dir", "--search-torch-dir"),
        ("search_python", "--search-python"),
    ):
        value = txt(key)
        if value:
            args += [flag, value]
    device = txt("search_device")
    if device and device != "auto":
        args += ["--search-device", device]
    if search == "full":
        missing = full_search_issues(s, root)
        if missing:
            errors.append("full 搜索环境不完整：" + "；".join(missing[:5]))

    # ---- prediction / display networks ----
    predict_mode = txt("predict_mode") or "default"
    if predict_mode == "on":
        args.append("--predict")
    elif predict_mode == "off":
        args.append("--no-predict")
    elif predict_mode == "auto":
        args.append("--predict-auto")
    elif predict_mode != "default":
        errors.append(f"预测模式无效：{predict_mode!r}")
    for key, flag in (("w_model", "--w-model"), ("v_model", "--v-model")):
        value = txt(key)
        if value:
            args += [flag, value]

    # ---- advisor / recovery ----
    if not s.get("advisor", True):
        args.append("--no-advisor")
        if txt("start_mode") != "autoplay":
            errors.append("关闭顾问面板（--no-advisor）时必须使用 Autoplay；Your play 需要顾问")
    else:
        args.append("--advisor")
    if txt("start_mode") == "autoplay":
        args.append("--autoplay")
    elif txt("start_mode") == "advise":
        args.append("--advise")
    else:
        errors.append(f"开局模式无效：{txt('start_mode')!r}")
    for key, label, flag_on, flag_off in (
        ("recover", "状态恢复", "--recover", "--no-recover"),
        ("refusal_resync", "拒绝命令后重新对齐", "--refusal-resync", "--no-refusal-resync"),
    ):
        tri = _tri_bool(errors, label, s.get(key, "auto"))
        if tri == "on":
            args.append(flag_on)
        elif tri == "off":
            args.append(flag_off)

    for key, flag in (
        ("recover_check", "--recover-check"),
        ("recover_adopt_every", "--recover-adopt-every"),
    ):
        number = _int_text(errors, flag, s.get(key, 0), 0, None, optional=False)
        if number:
            args += [flag, str(number)]
    polls = _int_text(errors, "--recover-check-polls", s.get("recover_check_polls", ""), 1, None,
                      optional=True)
    if polls is not None:
        args += ["--recover-check-polls", str(polls)]
    hud_procs = _int_text(errors, "HUD 线程数", s.get("hud_procs", 4), 0, 256)
    if hud_procs is not None and hud_procs != 4:
        args += ["--hud-procs", str(hud_procs)]

    # ---- route UI ----
    if s.get("history_route_enabled"):
        route_text = txt("history_route")
        if not route_text:
            errors.append("已启用历史路线 UI，但还没有选择 .run 历史记录")
        else:
            route_path = resolve_path(route_text, root)
            args += ["--history-route", str(route_path)]
            if not route_path.is_file():
                errors.append(f"找不到历史路线文件：{route_text}")
            else:
                record = read_history_record(route_path)
                if record is None:
                    errors.append("历史路线文件不是可识别的铁甲战士标准对局 .run 记录")
                elif not resuming:
                    if not chosen_seed_string:
                        errors.append("启用历史路线 UI 时必须填写该记录对应的种子（可用路线页“使用所选记录”自动填入）")
                    elif record.seed.upper() != chosen_seed_string.upper():
                        errors.append(
                            f"历史路线记录种子 {record.seed} 与本次种子 {chosen_seed_string} 不一致；"
                            "请在路线页重新选用记录，或修改种子"
                        )

    # ---- environment overrides ----
    env: dict[str, str] = {}
    if s.get("skip_controller_input"):
        env["SELFSTS_SKIP_CONTROLLER"] = "1"
    language = txt("language")
    if language:
        env["SELFSTS_LANGUAGE"] = language
    for key, env_name in (
        ("env_game_json", "SELFSTS_GAME_JSON"),
        ("env_game_dir", "SELFSTS_GAME_DIR"),
        ("env_mod_jar", "SELFSTS_MOD_JAR"),
        ("env_launch_jar", "SELFSTS_LAUNCH_JAR"),
    ):
        value = txt(key)
        if value:
            env[env_name] = str(resolve_path(value, root))

    # ---- environment required for this plan ----
    runtime_python = txt("runtime_python")
    chosen_python = resolve_path(runtime_python, root) if runtime_python else RUNTIME_PYTHON
    if not chosen_python.is_file():
        errors.append(f"找不到启动 Python：{runtime_python or RUNTIME_PYTHON}")
    env_game_json = txt("env_game_json")
    if env_game_json:
        override = resolve_path(env_game_json, root)
        if not override.is_file():
            errors.append(f"SELFSTS_GAME_JSON 指向的文件不存在：{env_game_json}")
        else:
            try:
                override_data = json.loads(override.read_text(encoding="utf-8"))
                if not isinstance(override_data, dict):
                    errors.append("SELFSTS_GAME_JSON 不是 game.json 对象")
                else:
                    missing_keys = [key for key in REQUIRED_GAME_KEYS if not _clean(override_data.get(key))]
                    if missing_keys:
                        errors.append("SELFSTS_GAME_JSON 不是完整的 game.json：缺少 " + "、".join(missing_keys))
            except Exception as exc:  # noqa: BLE001
                errors.append(f"SELFSTS_GAME_JSON 读取失败：{exc}")
    for key, env_name in (("env_mod_jar", "SELFSTS_MOD_JAR"), ("env_launch_jar", "SELFSTS_LAUNCH_JAR")):
        value = txt(key)
        if value and not resolve_path(value, root).is_file():
            errors.append(f"{env_name} 指向的文件不存在：{value}")
    game_paths = game_paths_for_ui(root)
    if not txt("env_game_json"):
        errors += environment_issues(game_paths, s, root)
    return LaunchPlan(args=args, env=env, errors=list(dict.fromkeys(errors)),
                      warnings=list(dict.fromkeys(warnings)), python=str(chosen_python))


def command_line(plan: LaunchPlan, python: Path | None = None) -> list[str]:
    """The concrete subprocess argv (before any env overrides)."""

    interpreter = python or (Path(plan.python) if plan.python else RUNTIME_PYTHON)
    return [str(interpreter), "-I", "-X", "utf8", "-u", "-m", "sts_bridge.play", *plan.args]


def format_command(plan: LaunchPlan, python: Path | None = None) -> str:
    """Readable PowerShell-style preview of the command + env."""

    def ps_quote(value: str) -> str:
        return '"' + value.replace('"', '`"') + '"'

    lines = []
    for key, value in plan.env.items():
        lines.append(f"$env:{key} = {ps_quote(value)}")
    lines.append("& " + subprocess.list2cmdline(command_line(plan, python)))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Recent runs / history picker
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BridgeRun:
    path: Path
    name: str
    when: str
    result: str
    floor: int | None
    seed: str


def recent_bridge_runs(root: Path = PROJECT_ROOT, limit: int = 20) -> list[BridgeRun]:
    """Recent run folders under runs/bridge, read-only."""

    base = root / "runs" / "bridge"
    if not base.is_dir():
        return []
    found: list[BridgeRun] = []
    for folder in base.iterdir():
        if not folder.is_dir():
            continue
        result = ""
        floor = None
        seed = ""
        result_path = folder / "result.json"
        if result_path.is_file():
            try:
                data = json.loads(result_path.read_text(encoding="utf-8"))
                result = "已完成" if data.get("ok") else "未完成"
                if isinstance(data.get("floor"), int):
                    floor = data["floor"]
            except Exception:
                result = "结果未知"
        else:
            result = "进行中/已中断"
        for name in ("job.json", "run_job.json"):
            path = folder / name
            if path.is_file():
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    seed = _clean(data.get("seed", "")) or _clean(data.get("seed_long", ""))
                    if not seed:
                        sl = data.get("seed_long")
                        if sl:
                            from sts_bridge import seeds

                            seed = seeds.get_string(int(sl))
                    break
                except Exception:
                    pass
        try:
            stat = folder.stat()
            when = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
        except OSError:
            when = ""
        found.append(BridgeRun(folder, folder.name, when, result, floor, seed))
    found.sort(key=lambda run: run.path.stat().st_mtime if run.path.exists() else 0, reverse=True)
    return found[:limit]


def recent_history_runs(root: Path = PROJECT_ROOT, limit: int = 50):
    """Return (records, total, runs_dir) from the host's run-history folder."""

    try:
        from sts_bridge import run_history

        raw = read_game_json(root / "game.json")
        game_jar = _clean(raw.get("game_jar", ""))
        if not game_jar:
            return [], 0, None
        runs_dir = resolve_path(game_jar, root).parent / "runs"
        records, total = run_history.recent_runs(runs_dir, limit)
        return records, total, runs_dir
    except Exception:
        return [], 0, None
