# Map hub (owner feedback #3 "MAP"), design draft

Status: **draft, not built.** Owner: "This is where people will go to their settlements, other peoples settlements and
to safezones/the city." Batch data layer and routing are built (NOTES 60, Config/Batches, Services/BatchService).
Research on teleports and matchmaking: docs/research/hub_and_batches.md.

## Purpose
One small, calm place (its own server, ~30 players) that is the crossroads of the game:
- **Your settlement**: your batch's 6 Hollow maps. Your den is on one of them (BatchMap / DenSlot).
- **Other settlements**: the other 5 maps of your batch (scouting, raiding: robbing stays inside your batch).
- **Crumbton** (the city / heists) and **safe zones**.

First join (owner pick): own den -> Map hub -> Crumbton. A den exit marker points new players to the hub.

## Layout (kid-readable, one screen wide)
- Centre: a big round **map table** (Blender): a carved wooden island model of the batch, 6 little settlement
  dioramas around it, each with a flag (map 1-6), your own one glowing. Walking up to a diorama shows a card:
  "Settlement 3 - 18 dens - 7 online" with a **Go** button.
- Ring around the table: **6 settlement gates** (archway + map number sign), same order as the table.
- North: big **Crumbton gate** (trolley station look, matches the existing exit gate kit).
- South: **safe garden** (spawn + hang-out spot).
- Everything visible is Blender-modelled (palette + toon textures of the island kit); parts only for collision and
  triggers. No UI gradients.

## Rules
- The hub is a safe zone: no robbing, no Bandit actions; everyone arrives as a Civilian.
- Gates use the Exit Point flow (C10): walk in -> destination card -> server checks -> TeleportAsync.
  Settlement gates go to the batch map's reserved server (`BatchService.hollowCode`, extended to take a map number),
  Crumbton to a public City server.
- Only your batch's maps are listed. Friend join (Config/Batches.FriendJoin) gets a "Join friend's batch" button
  on the friend's card later.

## Needs from the owner
- A new place in the experience for the hub (or a temporary island in The Hollow), see the MCQ sent 2026-12-07.
- Visual direction for the map table + gates: concept renders with 2-3 options before building.
