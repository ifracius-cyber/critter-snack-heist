# Rob Run Reimagined (working title): all-ages Roblox heist game

Original all-ages Roblox game in the grab-carry-extract heist genre, inspired by the Steam game ROB RUN but sharing none of its names, items or art.

- Read `docs/PLAYBOOK.md` before any work. Role briefs live in `docs/agents/` (copy that folder to `.claude/agents/` to register them as Claude Code subagents).
- Pipeline: Spec & contracts (game-director, lead-scripter) -> Graybox & assets (world-builder, blender-3d-artist, rigger-animator) -> Implementation (lead-scripter: src/ServerScriptService + src/ReplicatedStorage; ui-gameplay-scripter: src/StarterPlayer) -> Integration checklist.
- Tools: Roblox Studio (+ official Studio MCP), Rojo 7.7, Blender (3D), Canva (2D graphics: icons, thumbnails, pass art, UI art; see docs/agents/graphics-designer.md).
- Layout: `src/` Rojo-synced Luau, `assets/blender/` .blend + .fbx, `default.project.json`.
