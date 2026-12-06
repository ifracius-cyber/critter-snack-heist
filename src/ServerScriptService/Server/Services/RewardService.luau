--!strict
-- RewardService (stub): TODO daily/VIP/Den Club claims, season milestones (auto-granted at rollover today), invites, Cap Shop.
-- RemoteFunctions it owns answer { ok = false, err = "Unavailable" } so clients never hang.
local Util = require(script.Parent.Parent.Util)
local RemoteGuard = require(script.Parent.RemoteGuard)

local RewardService = {}

function RewardService.init()
	Util.stub("RewardService")
	RemoteGuard.onInvoke("RequestClaimReward", RemoteGuard.V.table, function(_player: Player, _payload: { [any]: any }): any
		return RemoteGuard.fail("Unavailable")
	end)
	RemoteGuard.onInvoke("RequestCapShopBuy", RemoteGuard.V.table, function(_player: Player, _payload: { [any]: any }): any
		return RemoteGuard.fail("Unavailable")
	end)
end

function RewardService.start() end

return RewardService
