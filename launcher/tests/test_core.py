"""Pure tests for the launcher's command builder.

Run with the bundled runtime:
    runtime\\python\\python.exe -m unittest launcher.tests.test_core -v
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

from launcher import core


def value_after(args: list[str], flag: str):
    return args[args.index(flag) + 1]


class BuilderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.defaults = core.default_settings()

    def assertHasFlags(self, args: list[str], *flags: str) -> None:
        for flag in flags:
            self.assertIn(flag, args)

    def make_history_file(self, directory: Path, seed: str, ascension: int = 20) -> Path:
        from sts_bridge import seeds

        data = {
            "character_chosen": "IRONCLAD",
            "seed_played": seeds.get_long(seed),
            "ascension_level": ascension,
            "floor_reached": 17,
            "victory": False,
            "timestamp": 1_797_700_000,
            "local_time": "20261220190000",
        }
        path = directory / f"history-{seed}.run"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    # ------------------------------------------------------------------ basics
    def test_default_plan_is_valid_and_recommended(self) -> None:
        plan = core.build_launch(self.defaults)
        self.assertEqual(plan.errors, [])
        self.assertHasFlags(
            plan.args, "--ascension", "--delay", "--search", "--advise",
            "--full-run", "--advisor", "--summary", "--no-hud",
        )
        self.assertEqual(value_after(plan.args, "--ascension"), "20")
        self.assertEqual(value_after(plan.args, "--delay"), "1")
        self.assertEqual(value_after(plan.args, "--search"), "off")
        self.assertNotIn("--seed", plan.args)
        self.assertEqual(plan.env, {"SELFSTS_LANGUAGE": "ZHS"})
        self.assertTrue(Path(plan.python).is_file())

    def test_all_advertised_options_can_be_generated(self) -> None:
        # The option declarations are the source of truth for "all options".
        launch_py = core.PROJECT_ROOT / "python" / "sts_bridge" / "launch.py"
        expected = set(re.findall(
            r'add_argument\(\s*"(--[a-zA-Z0-9_-]+)"',
            launch_py.read_text(encoding="utf-8"),
        ))
        self.assertGreaterEqual(len(expected), 59)
        plans = [core.build_launch(self.defaults)]

        recs, _total, _runs = core.recent_history_runs(limit=1)
        if recs:
            rec = recs[0]
            state = core.default_settings()
            state.update({
                "ascension": rec.ascension, "seed": rec.seed, "start_mode": "autoplay",
                "delay": 0.5, "pause": 1.25, "window": "1600x900", "fps": "30",
                "act_scope": "act1", "search": "all,-SHOP", "search_device": "cpu",
                "search_k": "5", "search_beta": "2.5", "search_macro_beta": "3.5",
                "search_max_plies": "6", "search_macro_max_plies": "12",
                "search_combat_k": "4", "search_horizon_turns": "2",
                "search_procs": "2", "search_seed": "7",
                "search_recipe": str(core.PROJECT_ROOT / "models/torch/recipe_full.json"),
                "search_torch_dir": str(core.PROJECT_ROOT / "models/torch"),
                "history_route_enabled": True, "history_route": str(rec.path),
                "policy_seed": 7, "name": "myrun", "timeout": "999",
                "keep_open": True, "verbose_game_log": True,
                "turn_on_screen_shake": True, "check_jar": False,
                "summary": False, "hud": True, "open_portal": False,
                "rng_fix": "off", "take_free_kills": False,
                "predict_mode": "on", "w_model": "none", "v_model": "none",
                "advisor": False, "recover": "on", "refusal_resync": "off",
                "recover_check": 10, "recover_adopt_every": 20,
                "recover_check_polls": "7", "hud_procs": 2, "character": "ironclad",
            })
            plans.append(core.build_launch(state))

        state = core.default_settings()
        state.update({
            "seed_long": "1", "act_scope": "act3", "mode": "log", "policy": "random",
            "model": str(core.PROJECT_ROOT / "models/pi3c10"), "actions": "[]",
            "predict_mode": "off", "recover": "off", "refusal_resync": "on",
            "rng_fix": "on", "summary": False, "hud": True,
            "start_mode": "autoplay", "advisor": False,
        })
        plans.append(core.build_launch(state))

        state = core.default_settings()
        state.update({"predict_mode": "auto", "recover": "auto"})
        plans.append(core.build_launch(state))

        with tempfile.TemporaryDirectory() as td:
            path = Path(td)
            run_dir = path / "run"
            run_dir.mkdir()
            save_file = path / "save.json"
            save_file.write_text("{}", encoding="utf-8")
            state = core.default_settings()
            state.update({
                "resume_mode": "run_dir", "resume_dir": str(run_dir),
                "resume_floor": 12, "after_fight": True,
            })
            plans.append(core.build_launch(state))
            state = core.default_settings()
            state.update({"resume_mode": "save", "resume_save": str(save_file)})
            plans.append(core.build_launch(state))

            search_dir = path / "torch"
            search_dir.mkdir()
            (search_dir / "recipe_full.json").write_text("{}", encoding="utf-8")
            (search_dir / "python.exe").write_text("", encoding="utf-8")
            for name in core.SEARCH_CHECKPOINTS:
                (search_dir / name).write_text("", encoding="utf-8")
            state = core.default_settings()
            state.update({
                "search": "full", "search_torch_dir": str(search_dir),
                "search_recipe": str(search_dir / "recipe_full.json"),
                "search_python": str(search_dir / "python.exe"),
            })
            plans.append(core.build_launch(state))

        generated = {a for plan in plans for a in plan.args if a.startswith("--")}
        self.assertEqual(expected - generated, set())
        self.assertTrue({
            "--no-summary", "--no-hud", "--no-open-portal", "--no-rng-fix",
            "--no-take-free-kills", "--no-predict", "--no-advisor", "--no-recover",
            "--no-refusal-resync",
        } <= generated)

    # -------------------------------------------------------------- validation
    def test_seed_validation_and_exclusivity(self) -> None:
        state = core.default_settings()
        state["seed"] = "ABCDEF123456"
        plan = core.build_launch(state)
        self.assertEqual(plan.errors, [])
        self.assertEqual(value_after(plan.args, "--seed"), "ABCDEF123456")

        state["seed"] = "NOT!VALID"
        self.assertTrue(any("无效的种子" in error for error in core.build_launch(state).errors))
        state = core.default_settings()
        state.update({"seed": "ABCDEF", "seed_long": "10"})
        self.assertTrue(any("互斥" in error for error in core.build_launch(state).errors))

    def test_advisor_needs_autoplay(self) -> None:
        state = core.default_settings()
        state["advisor"] = False
        self.assertTrue(any("Autoplay" in e for e in core.build_launch(state).errors))

    def test_window_and_custom_override(self) -> None:
        state = core.default_settings()
        state["window"] = "1000x700"
        self.assertTrue(any("16:9" in e for e in core.build_launch(state).errors))
        state = core.default_settings()
        state.update({"window": "1280x720", "window_custom": "1440x810"})
        plan = core.build_launch(state)
        self.assertEqual(plan.errors, [])
        self.assertEqual(value_after(plan.args, "--window"), "1440x810")

    def test_route_requires_matching_seed(self) -> None:
        seed = "ABCDEFGHJKLM"
        with tempfile.TemporaryDirectory() as td:
            path = self.make_history_file(Path(td), seed)
            state = core.default_settings()
            state.update({
                "seed": seed, "history_route_enabled": True,
                "history_route": str(path),
            })
            plan = core.build_launch(state)
            self.assertEqual(plan.errors, [])
            self.assertTrue(any(a.endswith(".run") for a in plan.args))
            state["seed"] = "ZZZZZZZZZZZZ"
            self.assertTrue(any("不一致" in e for e in core.build_launch(state).errors))
            state["seed"] = ""
            self.assertTrue(any("历史路线 UI" in e for e in core.build_launch(state).errors))

    def test_resume_modes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            state = core.default_settings()
            state.update({
                "resume_mode": "run_dir", "resume_dir": td, "resume_floor": 8,
                "after_fight": True, "ascension": 3, "seed": "ABCDEF",
                "act_scope": "act1",
            })
            plan = core.build_launch(state)
            self.assertEqual(plan.errors, [])
            self.assertIn("--resume", plan.args)
            self.assertIn("--floor", plan.args)
            self.assertIn("--after-fight", plan.args)
            self.assertNotIn("--ascension", plan.args)
            self.assertNotIn("--seed", plan.args)
            self.assertNotIn("--act1", plan.args)

            save = folder / "save.json"
            save.write_text("{}", encoding="utf-8")
            state = core.default_settings()
            state.update({"resume_mode": "save", "resume_save": str(save), "after_fight": True})
            plan = core.build_launch(state)
            self.assertHasFlags(plan.args, "--resume-save")
            self.assertEqual(plan.errors, [])
            self.assertNotIn("--after-fight", plan.args)
            state["mode"] = "log"
            self.assertTrue(any("shadow" in e for e in core.build_launch(state).errors))

    def test_full_search_environment_is_checked(self) -> None:
        state = core.default_settings()
        state["search"] = "full"
        self.assertTrue(any("full 搜索环境不完整" in e for e in core.build_launch(state).errors))
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            (folder / "recipe_full.json").write_text("{}", encoding="utf-8")
            (folder / "python.exe").write_text("", encoding="utf-8")
            for name in core.SEARCH_CHECKPOINTS:
                (folder / name).write_text("", encoding="utf-8")
            state.update({
                "search_torch_dir": td,
                "search_recipe": str(folder / "recipe_full.json"),
                "search_python": str(folder / "python.exe"),
            })
            plan = core.build_launch(state)
            self.assertEqual(plan.errors, [])
            self.assertHasFlags(plan.args, "--search-torch-dir", "--search-recipe", "--search-python")

    def test_environment_override_is_validated(self) -> None:
        state = core.default_settings()
        state["env_game_json"] = str(core.PROJECT_ROOT / "does-not-exist.json")
        self.assertTrue(any("SELFSTS_GAME_JSON" in e for e in core.build_launch(state).errors))

    def test_controller_bypass_is_opt_in(self) -> None:
        state = core.default_settings()
        self.assertNotIn("SELFSTS_SKIP_CONTROLLER", core.build_launch(state).env)
        state["skip_controller_input"] = True
        self.assertIn("SELFSTS_SKIP_CONTROLLER", core.build_launch(state).env)


if __name__ == "__main__":
    unittest.main()
