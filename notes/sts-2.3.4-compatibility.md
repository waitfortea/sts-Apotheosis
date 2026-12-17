# Slay the Spire V2.3.4 compatibility check

Tested on 2026-12-17 in the `compat/sts-2.3.4` worktree.

## Build under test

- Slay the Spire **V2.3.4 (12-18-2022)**, Steam build 10180494
- `desktop-1.0.jar` SHA-256: `cfad868ac8d65a88e71a0bf096fb09f78811e553effe0787c5309a655e081673`
- Java 1.8.0_144
- ModTheSpire 3.30.3, BaseMod 5.56.0, CommunicationMod 1.2.1
- Apotheosis bridge mod version 24
- Engine: Apotheosis 1.6.0, branch baseline `5ce7242` (local launcher, history, language and
  act-transition customisations) on top of `df4348f`

The game was started by the branch's own `play.cmd`; its profile and saves are isolated under
`bridge-game/`.

## Tests

All tests used the local Steam installation, the network policy `pi3c10`, default autoplay and
`--search off`.

| Test | Command | Result |
|---|---|---|
| Connect and start a run | `play.cmd --mode log --seed COMPAT234 --ascension 0 --timeout 90` | `ok: true`, reached Neow at floor 0 |
| Full A0 heart run | `play.cmd --name sts234-full-a0-1 --seed V234TEST --ascension 0 --timeout 3600 --summary` | `VICTORY`, floor 56, Heart killed, 884 decisions, 992 inputs, 0 adopted states, 0 human decisions |
| A20 Act 1 | `play.cmd --name sts234-a20-act1 --seed V234A20 --ascension 20 --act1 --timeout 600 --summary` | `ACT_END`, Act 1 won at floor 17, 255 decisions, 0 adopted states, 0 human decisions |

The full A0 run visited all four acts and killed the Heart with all three keys. Its result has
`"hazards": []`, `"adoptions": []` and `"recover": {}`. The A20 Act 1 run ended without a
divergence; its single `ethereal_order` entry is an ambiguity note (the exhaust pile ordering),
not a failed comparison.

Run logs are in:

- `runs/bridge/bridge_1797470769/` — connection test
- `runs/bridge/sts234-full-a0-1_1797470811/` — full A0 run (`result.json`, `summary.txt`)
- `runs/bridge/sts234-a20-act1_1797471889/` — A20 Act 1 run (`result.json`, `summary.txt`)

## Compatibility conclusion

No engine/game divergence or required state adoption occurred on V2.3.4 in these runs. No
engine compatibility changes were needed. The public V2.3.4 patch notes list only a Windows
startup fix for non-English usernames, which is consistent with the engine's V2.2 rules matching
the game.

This is a test branch, so it deliberately leaves the existing jar check and its "checked against
V2.2" startup note unchanged: `data/profile/jar.sha256` still pins the V2.2 GOG jar. Marking
V2.3.4 as an officially verified build would be a follow-up change.

Reference: [Slay the Spire V2.3.4 release note](https://steamcommunity.com/games/646570/announcements/detail/5201125680698695379).
