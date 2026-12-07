# Research only: MAP hub place + settlement BATCH system (feedback #3, held)

Status: **research, nothing built.** The brief says hold off on the hub place and the batch system until Mustafa says go.

## 1. Moving players between places (hub -> Crumbton / The Hollow)

- `TeleportService:TeleportAsync(placeId, players, teleportOptions)` is the current server-side call. It moves one or many players together and returns a `TeleportAsyncResult` (`PrivateServerId`, `ReservedServerAccessCode`).
- **Reserved servers**: set `TeleportOptions.ShouldReserveServer = true` to make a fresh private server of the target place, or `TeleportOptions.ReservedServerAccessCode = code` to send more players into the same one later. The older `ReserveServer(placeId)` + `TeleportToPrivateServer` still work, but TeleportAsync covers both.
- `TeleportOptions:SetTeleportData(table)` carries small data (party id, chosen spawn). **The client can read it, so it is not trusted**: keep crumbs, gumdrops and the backpack in DataStores and re-load them on arrival.
- Always wrap the call in `pcall` and retry on `TeleportInitFailed` (flood or busy). Group the friends who chose the same destination into one call so they land together.
- Places must be in the same experience (universe). Crumbton and The Hollow already are.

## 2. Settlement "batches" (which group of players shares a server)

- **MemoryStoreService** is the fit for live matchmaking state. It is fast, shared by every server and expires on its own.
  - `GetSortedMap("Batches")`: key = batch id, value = `{ place, accessCode, count, open }`, with an expiry of about 60-120 s that the host server refreshes. The hub reads it to pick a batch that isn't full.
  - `GetQueue("BatchJoin")`: optional queue if joins must be strictly first come, first served.
  - Limits scale with the number of players in the experience. Use `UpdateAsync` for count changes, never Get-then-Set, to avoid races.
- **DataStoreService** for the long-lived parts: which settlement or den a player belongs to and their saved progress. Not for live counts: it is too slow and rate-limited.
- **MessagingService** (optional): `PublishAsync("Batch:<id>", ...)` to tell a batch server that a player is coming, or to close a batch. Best effort only, so the MemoryStore entry stays the source of truth.

## 3. Shape of a later build (for when it is greenlit)

1. Hub server: the player picks a destination. `BatchService.find(place)` reads the sorted map, takes an open batch with room, or reserves a new server (`ShouldReserveServer`) and writes its access code into the map.
2. `TeleportAsync` with the access code; teleport data = `{ batchId }`.
3. Batch server: on start, it refreshes its map entry every 30 s (count = `#Players`) and marks itself closed when full or shutting down (`game:BindToClose`).
4. Fallbacks: if MemoryStore is down, teleport to a public server of the place.

Open questions for Mustafa: batch size (players per server), whether friends always share a batch, and whether a batch lasts across sessions (DataStore) or only while its server lives (MemoryStore only).
