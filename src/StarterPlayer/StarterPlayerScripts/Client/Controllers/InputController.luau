--!strict
-- InputController: Input Action System built in code, with a ContextActionService fallback.
--
-- Instance tree (client-local, PlayerScripts.InputContexts):
--   InputContexts (Folder)
--     Critter (InputContext, Priority 1000)  Grab Drop Scurry Hide Ping Emote Transform (hold F / L1 / "Bandit")
--     Ranger  (InputContext, Priority 1000)  Net Bubble Whistle Sprint Ping
--     Menu    (InputContext, Priority 2000, Sink true)  Back Confirm TabLeft TabRight
--     Hud     (InputContext, Priority 2500, always on)  Backpack (B / DPadRight)  Map (M / ButtonSelect)
--       Hud actions toggle their panels even while a menu is open (B closes the Backpack, M the Map).
--       <Action> (InputAction, Type Bool)
--         Key (InputBinding KeyCode=<keyboard>)  Pad (InputBinding KeyCode=<gamepad>)
--         Touch (InputBinding UIButton=<TouchButtons button>)   -- gameplay contexts
--         Touch_<n> (InputBinding UIButton=<modal button>)      -- Menu, via bindMenuButton
--
-- Exactly one of Critter/Ranger is enabled, matching player attribute Role. Menu is enabled while a
-- modal is open (pushMenu) and gameplay actions are ignored meanwhile.
-- The client only sends intents with CONTRACTS §3.2 payloads; the server validates everything.
-- Grab uses the ProximityPrompt hold flow on Snack-tagged models:
--   PromptButtonHoldBegan -> {phase="Begin"}, PromptTriggered -> "Complete", HoldEnded early -> "Cancel".

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local ContextActionService = game:GetService("ContextActionService")
local ProximityPromptService = game:GetService("ProximityPromptService")
local CollectionService = game:GetService("CollectionService")

local Controllers = script.Parent
local Net = require(Controllers.Net)
local TouchButtons = require(Controllers.TouchButtons)
local TransformController = require(Controllers.TransformController)
local Constants = require(ReplicatedStorage.Shared.Constants)

local player = Players.LocalPlayer

local InputController = {}

local K: any = Constants
local function const(name: string, default: number): number
	local v = K[name]
	return if type(v) == "number" then v else default
end

type ActionSpec = { name: string, label: string, key: Enum.KeyCode, pad: Enum.KeyCode, slot: number? }

local SPECS: { [string]: { ActionSpec } } = {
	Critter = {
		{ name = "Grab", label = "Grab", key = Enum.KeyCode.E, pad = Enum.KeyCode.ButtonX, slot = 1 },
		{ name = "Scurry", label = "Dash", key = Enum.KeyCode.LeftShift, pad = Enum.KeyCode.ButtonB, slot = 2 },
		{ name = "Hide", label = "Hide", key = Enum.KeyCode.C, pad = Enum.KeyCode.ButtonY, slot = 3 },
		{ name = "Drop", label = "Drop", key = Enum.KeyCode.G, pad = Enum.KeyCode.DPadDown, slot = 4 },
		{ name = "Ping", label = "Ping", key = Enum.KeyCode.T, pad = Enum.KeyCode.DPadUp, slot = 5 },
		{ name = "Emote", label = "Emote", key = Enum.KeyCode.V, pad = Enum.KeyCode.DPadLeft, slot = 6 }, -- B moved to Backpack (owner 2026-12-06)
		-- C7 (owner 2026-12-06): HOLD to transform Civilian <-> Bandit (TransformController, server-timed).
		{ name = "Transform", label = "Bandit", key = Enum.KeyCode.F, pad = Enum.KeyCode.ButtonL1, slot = 7 },
	},
	Ranger = {
		{ name = "Net", label = "Net", key = Enum.KeyCode.F, pad = Enum.KeyCode.ButtonR2, slot = 1 },
		{ name = "Bubble", label = "Bubble", key = Enum.KeyCode.Q, pad = Enum.KeyCode.ButtonL2, slot = 2 },
		{ name = "Sprint", label = "Sprint", key = Enum.KeyCode.LeftShift, pad = Enum.KeyCode.ButtonB, slot = 3 },
		{ name = "Whistle", label = "Whistle", key = Enum.KeyCode.R, pad = Enum.KeyCode.ButtonY, slot = 4 },
		{ name = "Ping", label = "Ping", key = Enum.KeyCode.T, pad = Enum.KeyCode.DPadUp, slot = 5 },
	},
	Hud = {
		{ name = "Backpack", label = "Backpack", key = Enum.KeyCode.B, pad = Enum.KeyCode.DPadRight },
		{ name = "Map", label = "Map", key = Enum.KeyCode.M, pad = Enum.KeyCode.ButtonSelect },
	},
	Menu = {
		{ name = "Back", label = "Back", key = Enum.KeyCode.Backspace, pad = Enum.KeyCode.ButtonB },
		{ name = "Confirm", label = "OK", key = Enum.KeyCode.Return, pad = Enum.KeyCode.ButtonA },
		{ name = "TabLeft", label = "<", key = Enum.KeyCode.Q, pad = Enum.KeyCode.ButtonL1 },
		{ name = "TabRight", label = ">", key = Enum.KeyCode.E, pad = Enum.KeyCode.ButtonR1 },
	},
}
local CONTEXT_PRIORITY: { [string]: number } = { Critter = 1000, Ranger = 1000, Menu = 2000, Hud = 2500 }

export type MenuHandlers = {
	back: (() -> ())?,
	confirm: (() -> ())?,
	tabLeft: (() -> ())?,
	tabRight: (() -> ())?,
}

type ActionHandler = { began: (() -> ())?, ended: (() -> ())? }

local useIAS = false
local contexts: { [string]: any } = {} -- InputContext instances (IAS path)
local menuActions: { [string]: any } = {} -- Menu InputActions (IAS path)
local menuTouchCount = 0
local casBound: { [string]: boolean } = {}
local enabled: { [string]: boolean } = {}
local handlers: { [string]: { [string]: ActionHandler } } = { Critter = {}, Ranger = {}, Menu = {}, Hud = {} }
local menuStack: { MenuHandlers } = {}
local cooldownUntil: { [string]: number } = {}

------------------------------------------------------------------ dispatch
local function dispatch(ctxName: string, actionName: string, down: boolean)
	if ctxName ~= "Menu" and ctxName ~= "Hud" and #menuStack > 0 then
		return
	end
	if not enabled[ctxName] then
		return
	end
	local h = handlers[ctxName][actionName]
	if not h then
		return
	end
	local fn = if down then h.began else h.ended
	if fn then
		task.spawn(fn)
	end
end

------------------------------------------------------------------ Input Action System path
local function buildIAS(): boolean
	local folder = Instance.new("Folder")
	folder.Name = "InputContexts"
	local ok, err = pcall(function()
		local new: any = Instance.new
		local boolType = (Enum :: any).InputActionType.Bool
		for ctxName, specs in SPECS do
			local ctx = new("InputContext")
			ctx.Name = ctxName
			ctx.Enabled = false
			ctx.Priority = CONTEXT_PRIORITY[ctxName]
			ctx.Sink = ctxName == "Menu"
			for _, spec in specs do
				local act = new("InputAction")
				act.Name = spec.name
				act.Type = boolType
				local kb = new("InputBinding")
				kb.Name = "Key"
				kb.KeyCode = spec.key
				kb.Parent = act
				local pad = new("InputBinding")
				pad.Name = "Pad"
				pad.KeyCode = spec.pad
				pad.Parent = act
				local touchBtn = TouchButtons.get(ctxName, spec.name)
				if touchBtn then
					local tb = new("InputBinding")
					tb.Name = "Touch"
					tb.UIButton = touchBtn
					tb.Parent = act
				end
				local ctxN, actN = ctxName, spec.name
				act.Pressed:Connect(function()
					dispatch(ctxN, actN, true)
				end)
				act.Released:Connect(function()
					dispatch(ctxN, actN, false)
				end)
				act.Parent = ctx
				if ctxName == "Menu" then
					menuActions[spec.name] = act
				end
			end
			ctx.Parent = folder
			contexts[ctxName] = ctx
		end
		folder.Parent = player:WaitForChild("PlayerScripts")
	end)
	if not ok then
		warn("[InputController] Input Action System unavailable, using ContextActionService:", err)
		folder:Destroy()
		table.clear(contexts)
		table.clear(menuActions)
	end
	return ok
end

------------------------------------------------------------------ ContextActionService fallback
local function casBind(ctxName: string)
	for _, spec in SPECS[ctxName] do
		local id = "CSH_" .. ctxName .. "_" .. spec.name
		local actionName = spec.name
		ContextActionService:BindActionAtPriority(id, function(_actionId: string, state: Enum.UserInputState, _input: InputObject): Enum.ContextActionResult?
			if state == Enum.UserInputState.Begin then
				dispatch(ctxName, actionName, true)
			elseif state == Enum.UserInputState.End or state == Enum.UserInputState.Cancel then
				dispatch(ctxName, actionName, false)
			end
			return Enum.ContextActionResult.Sink
		end, false, CONTEXT_PRIORITY[ctxName], spec.key, spec.pad)
	end
end

local function casUnbind(ctxName: string)
	for _, spec in SPECS[ctxName] do
		ContextActionService:UnbindAction("CSH_" .. ctxName .. "_" .. spec.name)
	end
end

local function wireTouchFallback(ctxName: string)
	for _, spec in SPECS[ctxName] do
		local btn = TouchButtons.get(ctxName, spec.name)
		if btn then
			local actionName = spec.name
			btn.InputBegan:Connect(function(input: InputObject)
				if input.UserInputType == Enum.UserInputType.Touch then
					dispatch(ctxName, actionName, true)
				end
			end)
			btn.InputEnded:Connect(function(input: InputObject)
				if input.UserInputType == Enum.UserInputType.Touch then
					dispatch(ctxName, actionName, false)
				end
			end)
		end
	end
end

------------------------------------------------------------------ context switching
local function setContextEnabled(ctxName: string, on: boolean)
	if enabled[ctxName] == on then
		return
	end
	enabled[ctxName] = on
	if useIAS then
		local ctx = contexts[ctxName]
		if ctx then
			ctx.Enabled = on
		end
	else
		if on and not casBound[ctxName] then
			casBind(ctxName)
			casBound[ctxName] = true
		elseif not on and casBound[ctxName] then
			casUnbind(ctxName)
			casBound[ctxName] = nil
		end
	end
end

local function currentRole(): string
	return if player:GetAttribute("Role") == "Ranger" then "Ranger" else "Critter"
end

local function applyRole()
	local role = currentRole()
	setContextEnabled("Critter", role == "Critter")
	setContextEnabled("Ranger", role == "Ranger")
	TouchButtons.setActive(role)
end

------------------------------------------------------------------ menu API
-- Open a menu layer. Returns a function that closes it. Enables the Menu context.
function InputController.pushMenu(h: MenuHandlers): () -> ()
	table.insert(menuStack, h)
	TransformController.ended() -- a hold never keeps running behind a menu
	setContextEnabled("Menu", true)
	TouchButtons.setMenuHidden(true)
	local popped = false
	return function()
		if popped then
			return
		end
		popped = true
		local idx = table.find(menuStack, h)
		if idx then
			table.remove(menuStack, idx)
		end
		if #menuStack == 0 then
			setContextEnabled("Menu", false)
			TouchButtons.setMenuHidden(false)
		end
	end
end

-- Always-on HUD shortcuts ("Backpack", "Map"): fn runs on press, also while a menu is open.
function InputController.onHudAction(actionName: string, fn: () -> ())
	handlers.Hud[actionName] = { began = fn }
end

function InputController.isMenuOpen(): boolean
	return #menuStack > 0
end

-- Adds a touch (UIButton) binding for a Menu action, e.g. a modal's close button -> "Back".
-- The button's own Activated handler should do the same thing (handlers must be idempotent).
function InputController.bindMenuButton(actionName: string, button: GuiButton)
	if not useIAS then
		return
	end
	local act = menuActions[actionName]
	if not act then
		return
	end
	pcall(function()
		menuTouchCount += 1
		local new: any = Instance.new
		local b = new("InputBinding")
		b.Name = "Touch_" .. menuTouchCount
		b.UIButton = button
		b.Parent = act
	end)
end

local function topMenu(): MenuHandlers?
	return menuStack[#menuStack]
end

------------------------------------------------------------------ gameplay helpers
local function rootPart(): BasePart?
	local char = player.Character
	local hrp = char and char:FindFirstChild("HumanoidRootPart")
	return if hrp and hrp:IsA("BasePart") then hrp else nil
end

local function critterState(): string
	return tostring(player:GetAttribute("CritterState") or "Safe")
end

-- Local spam guard + cosmetic sweep. The server owns the real cooldown.
local function tryCooldown(ctxName: string, actionName: string, seconds: number): boolean
	local key = ctxName .. actionName
	local now = os.clock()
	if (cooldownUntil[key] or 0) > now then
		return false
	end
	cooldownUntil[key] = now + seconds
	TouchButtons.setCooldown(ctxName, actionName, seconds)
	return true
end

local function aimPoint(maxDistance: number): (Vector3?, Vector3?)
	local cam = workspace.CurrentCamera
	if not cam then
		return nil, nil
	end
	local last = UserInputService:GetLastInputType()
	local useMouse = UserInputService.MouseEnabled
		and (last == Enum.UserInputType.MouseMovement or last == Enum.UserInputType.MouseButton1 or last == Enum.UserInputType.Keyboard)
	local screenPos = if useMouse then UserInputService:GetMouseLocation() else cam.ViewportSize / 2
	local ray = cam:ViewportPointToRay(screenPos.X, screenPos.Y)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	local exclude: { Instance } = {}
	if player.Character then
		table.insert(exclude, player.Character)
	end
	params.FilterDescendantsInstances = exclude
	local hit = workspace:Raycast(ray.Origin, ray.Direction * maxDistance, params)
	local point = if hit then hit.Position else ray.Origin + ray.Direction * maxDistance
	return point, ray.Direction
end

local function sendPing()
	if not tryCooldown("Any", "Ping", 1.5) then
		return
	end
	local point = aimPoint(300)
	if point then
		-- TODO(PingWheelController): wheel picks pingType; quick-tap = GoHere.
		Net.fire("RequestPing", { pingType = "GoHere", position = point })
	end
end

------------------------------------------------------------------ Grab (ProximityPrompt hold flow)
type SnackTrack = { prompt: ProximityPrompt, isLocal: boolean, conns: { RBXScriptConnection } }
local snacks: { [Model]: SnackTrack } = {}
local holding: { [ProximityPrompt]: boolean } = {}
local shownPrompt: ProximityPrompt? = nil

local function snackOfPrompt(prompt: ProximityPrompt): Model?
	local node: Instance? = prompt.Parent
	while node and node ~= workspace do
		if node:IsA("Model") and CollectionService:HasTag(node, "Pickup") then
			return node
		end
		node = node.Parent
	end
	return nil
end

local function refreshSnackPrompt(model: Model, track: SnackTrack)
	local state = critterState()
	local reserved = tonumber(model:GetAttribute("ReservedForUserId")) or 0
	local free = (tonumber(model:GetAttribute("CarrierUserId")) or 0) == 0
	track.prompt.Enabled = currentRole() == "Critter"
		and free
		and (reserved == 0 or reserved == player.UserId)
		and state ~= "InPen" and state ~= "Bubbled" and state ~= "Hidden"
end

local function trackSnack(inst: Instance)
	if not inst:IsA("Model") then
		return
	end
	local model = inst :: Model
	if snacks[model] then
		return
	end
	task.spawn(function()
		local prompt = model:FindFirstChildWhichIsA("ProximityPrompt", true)
		local isLocal = false
		if not prompt then
			-- Streaming: wait briefly for a part to attach a local prompt to.
			local part: BasePart? = model.PrimaryPart or model:FindFirstChildWhichIsA("BasePart", true)
			local waited = 0
			while not part and waited < 5 and model.Parent do
				task.wait(0.25)
				waited += 0.25
				part = model.PrimaryPart or model:FindFirstChildWhichIsA("BasePart", true)
			end
			if not part or not model.Parent then
				return
			end
			local p = Instance.new("ProximityPrompt")
			p.Name = "GrabPrompt"
			p.ActionText = "Grab"
			local snackId = model:GetAttribute("SnackId")
			p.ObjectText = if type(snackId) == "string" then snackId else ""
			p.MaxActivationDistance = const("GRAB_RANGE", 6)
			p.RequiresLineOfSight = false
			p.ClickablePrompt = true
			p.KeyboardKeyCode = Enum.KeyCode.E
			p.GamepadKeyCode = Enum.KeyCode.ButtonX
			p.Parent = part
			prompt = p
			isLocal = true
		end
		if not prompt or snacks[model] then
			return
		end
		prompt.HoldDuration = const("GRAB_HOLD", 0.3)
		local track: SnackTrack = { prompt = prompt, isLocal = isLocal, conns = {} }
		snacks[model] = track
		for _, attr in { "CarrierUserId", "ReservedForUserId" } do
			table.insert(track.conns, model:GetAttributeChangedSignal(attr):Connect(function()
				refreshSnackPrompt(model, track)
			end))
		end
		refreshSnackPrompt(model, track)
	end)
end

local function untrackSnack(inst: Instance)
	if not inst:IsA("Model") then
		return
	end
	local model = inst :: Model
	local track = snacks[model]
	if not track then
		return
	end
	snacks[model] = nil
	for _, c in track.conns do
		c:Disconnect()
	end
	holding[track.prompt] = nil
	if track.isLocal then
		track.prompt:Destroy()
	end
end

local function refreshAllSnackPrompts()
	for model, track in snacks do
		refreshSnackPrompt(model, track)
	end
end

local function setupGrabFlow()
	for _, inst in CollectionService:GetTagged("Pickup") do
		trackSnack(inst)
	end
	CollectionService:GetInstanceAddedSignal("Pickup"):Connect(trackSnack)
	CollectionService:GetInstanceRemovedSignal("Pickup"):Connect(untrackSnack)

	ProximityPromptService.PromptShown:Connect(function(prompt: ProximityPrompt)
		if snackOfPrompt(prompt) then
			shownPrompt = prompt
		end
	end)
	ProximityPromptService.PromptHidden:Connect(function(prompt: ProximityPrompt)
		if shownPrompt == prompt then
			shownPrompt = nil
		end
	end)

	-- Begin/Complete/Cancel are de-duplicated per prompt, so the native prompt key and the Grab
	-- InputAction (which drives InputHoldBegin/End) can both fire without double intents.
	ProximityPromptService.PromptButtonHoldBegan:Connect(function(prompt: ProximityPrompt, who: Player)
		if who ~= player or holding[prompt] then
			return
		end
		local snack = snackOfPrompt(prompt)
		if snack then
			holding[prompt] = true
			Net.fire("RequestGrabPickup", { phase = "Begin", pickup = snack })
		end
	end)
	ProximityPromptService.PromptTriggered:Connect(function(prompt: ProximityPrompt, who: Player)
		if who ~= player or not holding[prompt] then
			return
		end
		holding[prompt] = nil
		local snack = snackOfPrompt(prompt)
		if snack then
			Net.fire("RequestGrabPickup", { phase = "Complete", pickup = snack })
		end
	end)
	ProximityPromptService.PromptButtonHoldEnded:Connect(function(prompt: ProximityPrompt, who: Player)
		if who ~= player then
			return
		end
		-- Deferred: on a full hold Triggered may fire after HoldEnded; only cancel if still holding.
		task.defer(function()
			if holding[prompt] then
				holding[prompt] = nil
				local snack = snackOfPrompt(prompt)
				if snack then
					Net.fire("RequestGrabPickup", { phase = "Cancel", pickup = snack })
				end
			end
		end)
	end)

	player:GetAttributeChangedSignal("Role"):Connect(refreshAllSnackPrompts)
	player:GetAttributeChangedSignal("CritterState"):Connect(refreshAllSnackPrompts)
end

------------------------------------------------------------------ action handlers
local function nearestHideSpot(): Model?
	local hrp = rootPart()
	if not hrp then
		return nil
	end
	local best: Model? = nil
	local bestDist = const("HIDE_RANGE", 6) + 1
	for _, inst in CollectionService:GetTagged("HideSpot") do
		if inst:IsA("Model") and inst:GetAttribute("Occupied") ~= true then
			local spot = inst :: Model
			local d = (spot:GetPivot().Position - hrp.Position).Magnitude
			if d < bestDist then
				best, bestDist = spot, d
			end
		end
	end
	return best
end

local function nearestNetTarget(): Player?
	local hrp = rootPart()
	if not hrp then
		return nil
	end
	local now = workspace:GetServerTimeNow()
	local best: Player? = nil
	local bestDist = const("NET_RANGE", 8) + const("RANGE_SLACK", 2)
	for _, other in Players:GetPlayers() do
		if other ~= player and other:GetAttribute("Role") ~= "Ranger" then
			local st = other:GetAttribute("CritterState")
			local revealed = (tonumber(other:GetAttribute("RevealedUntil")) or 0) > now
			-- v2 (CONTRACTS §3.2): only Bandits can be netted (server also needs Bubbled or <= 40 Health)
			local catchable = other:GetAttribute("Team") == "Bandit" and (st ~= "Hidden" or revealed)
			local char = other.Character
			local ohrp = char and char:FindFirstChild("HumanoidRootPart")
			if catchable and ohrp and ohrp:IsA("BasePart") then
				local d = (ohrp.Position - hrp.Position).Magnitude
				if d < bestDist then
					best, bestDist = other, d
				end
			end
		end
	end
	return best
end

local function registerHandlers()
	local critter = handlers.Critter
	critter.Grab = {
		began = function()
			local p = shownPrompt
			if p and p.Enabled then
				p:InputHoldBegin()
			end
		end,
		ended = function()
			local p = shownPrompt
			if p then
				p:InputHoldEnd()
			end
		end,
	}
	critter.Drop = {
		began = function()
			if tryCooldown("Critter", "Drop", 0.5) then
				Net.fire("RequestDropSnack", {}) -- uid nil = top of stack
			end
		end,
	}
	critter.Scurry = {
		began = function()
			local st = critterState()
			if st == "Bubbled" or st == "InPen" or st == "Hidden" then
				return
			end
			if tryCooldown("Critter", "Scurry", 8) then
				-- v2: Scurry is now the Charge Dash power (server-simulated)
				local hrp = rootPart()
				local dir = if hrp then hrp.CFrame.LookVector else Vector3.new(0, 0, -1)
				Net.fire("RequestAttack", { power = "ChargeDash", direction = dir })
			end
		end,
	}
	critter.Hide = {
		began = function()
			if critterState() == "Hidden" then
				Net.fire("RequestHide", {}) -- spot nil = leave hide spot
				return
			end
			local spot = nearestHideSpot()
			if spot and tryCooldown("Critter", "Hide", const("HIDE_COOLDOWN", 10)) then
				Net.fire("RequestHide", { spot = spot })
			end
		end,
	}
	critter.Ping = { began = sendPing }
	-- Hold: began = press, ended = release. Opening a menu also cancels (pushMenu), since dispatch drops the
	-- release while a menu is open.
	critter.Transform = {
		began = TransformController.began,
		ended = TransformController.ended,
	}
	critter.Emote = {
		began = function()
			if tryCooldown("Critter", "Emote", 2) then
				-- TODO(EmoteWheelController): wheel picks the emote; default free wave.
				Net.fire("RequestEmote", { emoteId = "emote_wave" })
			end
		end,
	}

	local ranger = handlers.Ranger
	ranger.Net = {
		began = function()
			if tryCooldown("Ranger", "Net", const("NET_COOLDOWN", 1.2)) then
				-- Target is only a hint; the server picks/validates the catch.
				Net.fire("RequestNetSwing", { target = nearestNetTarget() })
			end
		end,
	}
	ranger.Bubble = {
		began = function()
			if not tryCooldown("Ranger", "Bubble", const("BUBBLE_COOLDOWN", 6)) then
				return
			end
			local point, camDir = aimPoint(const("BUBBLE_RANGE", 40) * 3)
			local char = player.Character
			local head = char and char:FindFirstChild("Head")
			local hrp = rootPart()
			local origin: Vector3? = nil
			if head and head:IsA("BasePart") then
				origin = head.Position
			elseif hrp then
				origin = hrp.Position + Vector3.new(0, 1.5, 0)
			end
			local dir: Vector3? = nil
			if point and origin then
				local d = point - origin
				if d.Magnitude > 0.5 then
					dir = d.Unit
				end
			end
			dir = dir or camDir
			if dir then
				Net.fire("RequestBubbleShot", { direction = dir.Unit })
			end
		end,
	}
	ranger.Whistle = {
		began = function()
			if tryCooldown("Ranger", "Whistle", const("WHISTLE_COOLDOWN", 20)) then
				Net.fire("RequestWhistle", {})
			end
		end,
	}
	ranger.Sprint = {
		began = function()
			if tryCooldown("Ranger", "Sprint", const("SPRINT_COOLDOWN", 6)) then
				Net.fire("RequestSprint", {})
			end
		end,
	}
	ranger.Ping = { began = sendPing }

	local menu = handlers.Menu
	local function menuCall(pick: (MenuHandlers) -> (() -> ())?): ActionHandler
		return {
			began = function()
				local top = topMenu()
				local fn = if top then pick(top) else nil
				if fn then
					fn()
				end
			end,
		}
	end
	menu.Back = menuCall(function(m: MenuHandlers)
		return m.back
	end)
	menu.Confirm = menuCall(function(m: MenuHandlers)
		return m.confirm
	end)
	menu.TabLeft = menuCall(function(m: MenuHandlers)
		return m.tabLeft
	end)
	menu.TabRight = menuCall(function(m: MenuHandlers)
		return m.tabRight
	end)
end

------------------------------------------------------------------ init
function InputController.init()
	Net.preload({
		"RequestGrabPickup", "RequestDropSnack", "RequestAttack", "RequestHide", "RequestPing", "RequestEmote",
		"RequestNetSwing", "RequestBubbleShot", "RequestWhistle", "RequestSprint",
	})

	-- Touch buttons must exist before bindings reference them.
	for _, ctxName in { "Critter", "Ranger" } do
		for _, spec in SPECS[ctxName] do
			TouchButtons.create(ctxName, spec.name, spec.label, spec.slot or 1)
		end
	end

	registerHandlers()
	useIAS = buildIAS()
	if not useIAS then
		wireTouchFallback("Critter")
		wireTouchFallback("Ranger")
	end

	applyRole()
	setContextEnabled("Hud", true)
	player:GetAttributeChangedSignal("Role"):Connect(applyRole)
	-- Hold-to-transform touch button: only while a transform can happen; label says what you become.
	local function refreshTransformButton()
		local on = TransformController.available()
		TouchButtons.setActionVisible("Critter", "Transform", on)
		local btn = TouchButtons.get("Critter", "Transform")
		if btn then
			local locked = TransformController.locked() -- feedback #3 Bandit lock
			btn.Text = if locked then "Locked" else TransformController.target()
			btn.TextTransparency = if locked then 0.4 else 0
		end
	end
	for _, attr in { "Team", "Role", "BanditLocked" } do
		player:GetAttributeChangedSignal(attr):Connect(refreshTransformButton)
	end
	refreshTransformButton()
	setupGrabFlow()
end

return InputController
