--!strict
-- Redeem codes (CONTRACTS §8e). Server-only on purpose: clients never see the list.
-- Key = the code in UPPER CASE (input is upper-cased and stripped of spaces before lookup, max 20 chars).
--   reward.kind  "Crumbs"   -> Banked Crumbs (seasonal wallet; resets with the Season like any Crumbs)
--                "Gumdrops" -> permanent Gumdrops
--                "Cosmetic" -> permanent cosmetic itemId (Config/Cosmetics), no-op if already owned
--   expiresAt     optional unix seconds (os.time()); after it the code answers CodeExpired
--   maxPerAccount times one account may redeem it (default 1); counted in profile.permanent.codesRedeemed
-- Kid-fair: codes give small earnable rewards only; nothing that changes Bandit vs Ranger outcomes.

export type CodeReward = { kind: "Crumbs" | "Gumdrops" | "Cosmetic", amount: number?, itemId: string? }
export type CodeDef = { reward: CodeReward, expiresAt: number?, maxPerAccount: number? }

local Codes: { [string]: CodeDef } = {
	-- Launch starter code (documented in docs/progress/NOTES.md row 23 and CONTRACTS §8e).
	CRUMBTON = { reward = { kind = "Crumbs", amount = 250 }, maxPerAccount = 1 },
}

return Codes
