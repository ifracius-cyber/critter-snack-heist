--!strict
-- TrapService (stub): TODO("v0.4 multi-place") trap unlock/place/trigger/re-arm (Hollow place).
-- RemoteFunctions it owns answer { ok = false, err = "Unavailable" } so clients never hang.
local Util = require(script.Parent.Parent.Util)
local RemoteGuard = require(script.Parent.RemoteGuard)

local TrapService = {}

function TrapService.init()
	Util.stub("TrapService")
	RemoteGuard.onInvoke("RequestPlaceTrap", RemoteGuard.V.table, function(_player: Player, _payload: { [any]: any }): any
		return RemoteGuard.fail("Unavailable")
	end)
end

function TrapService.start() end

return TrapService
