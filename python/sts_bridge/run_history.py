"""Browse the host's recent Slay the Spire run-history seeds and start Apotheosis with one.

    uv run python -m sts_bridge.run_history
    uv run python -m sts_bridge.run_history --list
    uv run python -m sts_bridge.run_history --choice 2 --ascension 15 -- --act1

The original game writes finished runs to ``<game>/runs/[N_]CLASS/*.run``.
Only those files are read; they are never changed. Apotheosis currently
supports the Ironclad, so other characters and non-standard (daily, trial or
endless) records are hidden. A run's numeric ``seed_played`` is rendered with
the game's own SeedHelper encoding, which is what ``play --seed`` accepts.
The selected record's ``path_taken`` is passed to play as ``--history-route``,
so the game's map draws that run's route (the bridge mod's version 25).
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Sequence

from . import gamedir, seeds

CHARACTER = "IRONCLAD"
CHARACTER_NAME = "铁甲战士"
DEFAULT_LIMIT = 10
MAX_LIMIT = 50
# These belong to the history launcher (or would make it ignore the chosen seed).
RESERVED_PLAY_OPTIONS = ("--seed", "--seed-long", "--ascension", "--resume", "--resume-save", "--history-route")


@dataclass(frozen=True)
class HistoricalRun:
    path: Path
    timestamp: float
    when: str
    ascension: int
    seed: str
    floor: int
    victory: bool

    @property
    def result(self) -> str:
        if self.victory:
            return "胜利"
        return f"止步第{self.floor}层" if self.floor else "未记录层数"


def _when(data: dict, timestamp: float) -> str:
    """The host's local end time recorded by the game, when it can be read."""
    local_time = str(data.get("local_time") or "")
    try:
        return datetime.strptime(local_time, "%Y%m%d%H%M%S").strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M")


def read_run(path: Path) -> HistoricalRun | None:
    """One supported, replayable run record, or None for an unrelated/broken record."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict) or str(data.get("character_chosen") or "").upper() != CHARACTER:
        return None
    if data.get("is_daily") or data.get("is_trial") or data.get("is_endless"):
        return None
    try:
        seed = int(data["seed_played"])
        ascension = int(data.get("ascension_level") or 0)
        floor = int(data.get("floor_reached") or 0)
        timestamp_value = data.get("timestamp")
        if isinstance(timestamp_value, (int, float)) and not isinstance(timestamp_value, bool):
            timestamp = float(timestamp_value)
        elif path.stem.isdigit():
            timestamp = float(path.stem)
        else:
            timestamp = path.stat().st_mtime
    except (KeyError, TypeError, ValueError, OSError):
        return None
    if not 0 <= ascension <= 20:
        return None
    try:
        seed_text = seeds.get_string(seed)
    except (TypeError, ValueError):
        return None
    if not seed_text:
        return None
    return HistoricalRun(path=path, timestamp=timestamp, when=_when(data, timestamp), ascension=ascension,
                         seed=seed_text, floor=floor, victory=bool(data.get("victory")))


def recent_runs(runs_dir: Path, limit: int = DEFAULT_LIMIT) -> tuple[list[HistoricalRun], int]:
    """The newest ``limit`` supported runs and the total number of supported runs."""
    found: list[HistoricalRun] = []
    for path in runs_dir.rglob("*.run"):
        run = read_run(path)
        if run is not None:
            found.append(run)
    found.sort(key=lambda run: (run.timestamp, run.path.name), reverse=True)
    return found[:limit], len(found)


def show_runs(runs: Sequence[HistoricalRun], total: int, runs_dir: Path) -> None:
    print(f"历史对局目录：{runs_dir}")
    print(f"仅列出 Apotheosis 可玩的{CHARACTER_NAME}标准对局，按结束时间从新到旧。")
    if not runs:
        print("\n未找到可用的历史种子。请先在原版《杀戮尖塔》中完成一局铁甲战士标准对局。")
        return
    print(f"共找到 {total} 局，显示最近 {len(runs)} 局：\n")
    for index, run in enumerate(runs, 1):
        print(f"[{index:>2}] {run.when} | 进阶 {run.ascension:<2} | 种子 {run.seed:<13} | {run.result}")


def ask_choice(count: int) -> int | None:
    """Ask for a 1-based run number; None means cancel."""
    while True:
        answer = input("请输入要使用的编号（输入 0 取消）：").strip()
        if answer == "0":
            return None
        if answer.isdigit():
            number = int(answer)
            if 1 <= number <= count:
                return number
        print(f"编号无效，请输入 1 到 {count} 的整数，或输入 0 取消。")


def ask_ascension(original: int) -> int:
    """Ask for an Ascension 0-20; an empty answer keeps the original run's level."""
    while True:
        answer = input(f"请输入进阶等级（0-20，直接回车沿用原局 A{original}）：").strip()
        if not answer:
            return original
        if answer.isdigit():
            level = int(answer)
            if 0 <= level <= 20:
                return level
        print("进阶等级无效，请输入 0 到 20 的整数，或直接回车沿用原局。")


def _reserved_options(arguments: Sequence[str]) -> list[str]:
    names = {argument.split("=", 1)[0] for argument in arguments}
    return sorted(names.intersection(RESERVED_PLAY_OPTIONS))


def _ascension_argument(value: str) -> int:
    try:
        level = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("进阶等级必须是 0 到 20 的整数") from None
    if not 0 <= level <= 20:
        raise argparse.ArgumentTypeError("进阶等级必须在 0 到 20 之间")
    return level


def _limit_argument(value: str) -> int:
    try:
        limit = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("数量必须是整数") from None
    if not 1 <= limit <= MAX_LIMIT:
        raise argparse.ArgumentTypeError(f"数量必须在 1 到 {MAX_LIMIT} 之间")
    return limit


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m sts_bridge.run_history",
        description="查找主机上最近的《杀戮尖塔》铁甲战士对局种子，并选择一条启动 Apotheosis。",
        epilog=("不带参数时进入交互选择。--choice 选择编号（1 起），--ascension 覆盖原局进阶；"
                "地图上会显示所选对局的历史路线。其余无法识别的参数原样传给 play.cmd，例如 --act1、--window 1600x900。"),
    )
    ap.add_argument("--list", action="store_true", help="只列出历史对局，不启动游戏")
    ap.add_argument("--limit", type=_limit_argument, default=DEFAULT_LIMIT, metavar="N",
                    help=f"显示最近 N 局（1-{MAX_LIMIT}，默认 {DEFAULT_LIMIT}）")
    ap.add_argument("--choice", type=int, metavar="N", help="直接选择第 N 条历史记录（从 1 开始）")
    ap.add_argument("--ascension", type=_ascension_argument, metavar="A",
                    help="启动进阶 0-20；省略时交互询问，配合 --choice 时沿用原局进阶")
    ap.add_argument("--game", type=Path, metavar="DIR",
                    help="原版游戏目录（含 runs 子目录）；省略时使用 game.json 配置的游戏")
    args, play_args = ap.parse_known_args(argv)
    # The examples use ``--`` to separate play's own options; argparse keeps that marker among the unknown options,
    # and launch does not know it.
    play_args = [a for a in play_args if a != "--"]

    reserved = _reserved_options(play_args)
    if reserved:
        print(f"这些参数由历史种子启动器管理，不能在后面重复指定：{', '.join(reserved)}", file=sys.stderr)
        print("种子与进阶请分别使用 --choice、--ascension。", file=sys.stderr)
        return 2

    if args.game is not None:
        game_dir = args.game.expanduser().resolve()
    else:
        # A copied project's game.json still names the old computer's paths.  Find or ask for this computer's
        # installation before looking for its run-history folder (the game's own --game argument keeps its old
        # meaning, to point at a separate native runs folder).
        from . import bootstrap

        if not bootstrap.ensure_game_config():
            return 2
        try:
            game_dir = gamedir.game_files().game_jar.parent
        except SystemExit as error:
            print(f"无法定位原版游戏目录：{error}", file=sys.stderr)
            return 2
    runs_dir = game_dir / "runs"
    if not runs_dir.is_dir():
        print(f"没有找到原版历史记录目录：{runs_dir}", file=sys.stderr)
        print("请确认 game.json 指向原版游戏，或先用原版完成一局并选择 --game DIR。", file=sys.stderr)
        return 1

    runs, total = recent_runs(runs_dir, args.limit)
    show_runs(runs, total, runs_dir)
    if args.list:
        return 0 if runs else 1
    if not runs:
        return 1

    interactive = args.choice is None
    if interactive:
        try:
            choice = ask_choice(len(runs))
            if choice is None:
                print("已取消。")
                return 0
        except (EOFError, KeyboardInterrupt):
            print("\n已取消。")
            return 130
    else:
        choice = args.choice
        if not 1 <= choice <= len(runs):
            print(f"选择编号无效：{choice}。当前可选的编号是 1 到 {len(runs)}。", file=sys.stderr)
            return 2

    selected = runs[choice - 1]
    ascension = args.ascension
    if ascension is None:
        if interactive:
            try:
                ascension = ask_ascension(selected.ascension)
            except (EOFError, KeyboardInterrupt):
                print("\n已取消。")
                return 130
        else:
            ascension = selected.ascension

    print(f"\n已选择 [{choice}]：{selected.when}，进阶 A{selected.ascension}，种子 {selected.seed}（{selected.result}）")
    print(f"Apotheosis 正在启动：种子 {selected.seed}，进阶 {ascension}（默认简体中文）...")
    print("游戏地图会用橙色标出这一局的历史路线（同一种子的地图节点；同类型节点不唯一时会画出所有可能分支）。")
    from . import play
    return play.main(["--seed", selected.seed, "--ascension", str(ascension), "--history-route", str(selected.path),
                      *play_args])


if __name__ == "__main__":
    raise SystemExit(main())
