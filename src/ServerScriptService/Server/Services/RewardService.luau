--!strict
-- RewardService: redeem codes (RequestRedeemCode, CONTRACTS §8e). Still TODO: daily/VIP/Den Club claims,
-- season milestones (auto-granted at rollover today), invites, Cap Shop.
-- RemoteFunctions it does not implement yet answer { ok = false, err = "Unavailable" } so clients never hang.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Cosmetics = require(ReplicatedStorage.Shared.Config.Cosmetics)
local Codes = require(script.Parent.Parent.Config.Codes)
local Util = require(script.Parent.Parent.Util)
local RemoteGuard = require(script.Parent.RemoteGuard)
local DataService = require(script.Parent.DataService)
local EconomyService = require(script.Parent.EconomyService)
local TelemetryService = require(script.Parent.TelemetryService)

local RewardService = {}

local MAX_CODE_LEN = 20

type RedeemPayload = { code: string }

-- {code: string} with 1..20 characters (after trimming); anything else is a bad payload.
local function validateRedeem(v: any): RedeemPayload?
	if type(v) ~= "table" or type(v.code) ~= "string" then
		return nil
	end
	local raw = v.code :: string
	if #raw == 0 or #raw > MAX_CODE_LEN then
		return nil
	end
	return { code = raw }
end

local function normalize(code: string): string
	return string.upper((string.gsub(code, "%s", "")))
end

local function rewardText(reward: Codes.CodeReward): string
	if reward.kind == "Cosmetic" then
		local def = Cosmetics.Items[reward.itemId or ""]
		return if def then def.displayName else "a cosmetic"
	end
	return ("+%d %s"):format(reward.amount or 0, reward.kind)
end

local function handleRedeem(player: Player, payload: RedeemPayload): any
	local p = DataService.get(player)
	if not p then
		return RemoteGuard.fail("DataNotLoaded")
	end
	local key = normalize(payload.code)
	local def = Codes[key]
	if not def then
		return RemoteGuard.fail("InvalidCode")
	end
	if def.expiresAt and os.time() > def.expiresAt then
		return RemoteGuard.fail("CodeExpired")
	end
	local perm = p.permanent
	if type(perm.codesRedeemed) ~= "table" then
		perm.codesRedeemed = {}
	end
	local used = perm.codesRedeemed[key] or 0
	if used >= (def.maxPerAccount or 1) then
		return RemoteGuard.fail("AlreadyClaimed")
	end

	local reward = def.reward
	local amount = math.floor(reward.amount or 0)
	if reward.kind == "Cosmetic" then
		if not reward.itemId or not Cosmetics.Items[reward.itemId] then
			warn("[RewardService] code " .. key .. " has an unknown cosmetic")
			return RemoteGuard.fail("Unavailable")
		end
	elseif amount <= 0 then
		warn("[RewardService] code " .. key .. " has no amount")
		return RemoteGuard.fail("Unavailable")
	end

	-- Mark first, then grant (same thread, no yields in between: a second invoke can't double-dip).
	perm.codesRedeemed[key] = used + 1
	DataService.markChanged(player, { "permanent", "codesRedeemed" })
	if reward.kind == "Crumbs" then
		-- Banked (seasonal) wallet; NotifyPayout source "Code" shows the toast. Not counted as earned.
		EconomyService.addBanked(player, amount, "Code", 0)
	elseif reward.kind == "Gumdrops" then
		perm.gumdrops += amount
		DataService.markChanged(player, { "permanent", "gumdrops" })
		Util.toast(player, "code_redeemed", { code = key, reward = rewardText(reward) })
	else
		perm.cosmetics[reward.itemId :: string] = true
		DataService.markChanged(player, { "permanent", "cosmetics" })
		Util.toast(player, "code_redeemed", { code = key, reward = rewardText(reward) })
	end
	TelemetryService.log("CodeRedeemed", { userId = player.UserId, code = key })
	if not DataService.isBot(player) then
		task.spawn(DataService.saveNow, player)
	end
	return RemoteGuard.ok({ code = key, kind = reward.kind, amount = amount, itemId = reward.itemId, text = rewardText(reward) })
end

function RewardService.init()
	RemoteGuard.onInvoke("RequestRedeemCode", validateRedeem, handleRedeem)
	RemoteGuard.onInvoke("RequestClaimReward", RemoteGuard.V.table, function(_player: Player, _payload: { [any]: any }): any
		return RemoteGuard.fail("Unavailable")
	end)
	RemoteGuard.onInvoke("RequestCapShopBuy", RemoteGuard.V.table, function(_player: Player, _payload: { [any]: any }): any
		return RemoteGuard.fail("Unavailable")
	end)
end

function RewardService.start() end

return RewardService
