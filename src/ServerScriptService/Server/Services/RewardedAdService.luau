--!strict
-- RewardedAdService (stub): TODO "Double this haul": GetAdAvailabilityNowAsync + PolicyService, reward via Ad_DoubleHaul receipt (grant already wired in ShopService/EconomyService).
-- RemoteFunctions it owns answer { ok = false, err = "Unavailable" } so clients never hang.
local Util = require(script.Parent.Parent.Util)
local RemoteGuard = require(script.Parent.RemoteGuard)

local RewardedAdService = {}

function RewardedAdService.init()
	Util.stub("RewardedAdService")
	RemoteGuard.onInvoke("RequestRewardedAd", RemoteGuard.V.table, function(_player: Player, _payload: { [any]: any }): any
		return RemoteGuard.fail("Unavailable")
	end)
end

function RewardedAdService.start() end

return RewardedAdService
