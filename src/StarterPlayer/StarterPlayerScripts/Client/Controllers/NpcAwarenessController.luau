--!strict
-- NpcAwarenessController (CONTRACTS §8g): remote-free overhead UI for NPC awareness, read from model attributes.
--   Bot Rangers (workspace.RuntimeNpcs, Team = "Ranger") and townsfolk (workspace.RuntimeTownsfolk):
--     Awareness (BillboardGui) -> Badge (round cream disc, flat, dark outline, hard shadow) -> Fill (rises with
--       Suspicion, gold; red at "!"), Mark ("?" while suspicious / searching, "!" when alerted or AlertUntil)
--   Townsfolk only:
--     Awareness -> Call (bar + "Calling the Rangers") while CallMeter > 0
--     Awareness -> Speech (cream pill, e.g. "Paws up!") while SpeechUntil > server time
--     Awareness -> Name (NpcName, small, near only)
-- Bakery Wood palette, flat colors only (no gradients, no TextScaled). TODO(graphics-designer): swap the "?" / "!"
-- text marks for painted flat glyphs glyph_suspect / glyph_alert when they exist (UI_STYLE §3.2b).
local RunService = game:GetService("RunService")

local UiTheme = require(script.Parent.UiTheme)

local NpcAwarenessController = {}

local C = UiTheme.Colors

-- Owner feedback #2 (2026-12-06), parked behind flags (not deleted):
--  B5: no overhead names for townsfolk -> the Name label is never shown.
--  Bots blend in as real players (coordinator, same day): no overhead UI on bot models at all, so bot Rangers
--  lose their "?" / "!" sight badge (a real Ranger has none). Townsfolk keep theirs.
local SHOW_TOWNSFOLK_NAMES = false
local SHOW_BOT_AWARENESS = false

type Ui = {
	gui: BillboardGui, badge: Frame, fill: Frame, mark: TextLabel,
	call: Frame?, callFill: Frame?, speech: TextLabel?, name: TextLabel?, townsfolk: boolean,
}
local uis: { [Model]: Ui } = {}

local function stroke(parent: GuiObject, thickness: number, color: Color3?)
	local s = Instance.new("UIStroke")
	s.Color = color or C.Outline
	s.Thickness = thickness
	s.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
	s.LineJoinMode = Enum.LineJoinMode.Round
	s.Parent = parent
end

local function corner(parent: GuiObject, scale: number)
	local c = Instance.new("UICorner")
	c.CornerRadius = UDim.new(scale, 0)
	c.Parent = parent
end

local function textStroke(parent: TextLabel, thickness: number)
	local s = Instance.new("UIStroke")
	s.Color = C.Outline
	s.Thickness = thickness
	s.ApplyStrokeMode = Enum.ApplyStrokeMode.Contextual
	s.LineJoinMode = Enum.LineJoinMode.Round
	s.Parent = parent
end

local function frame(parent: Instance, name: string, size: UDim2, pos: UDim2, color: Color3): Frame
	local f = Instance.new("Frame")
	f.Name = name
	f.Size = size
	f.Position = pos
	f.BackgroundColor3 = color
	f.BorderSizePixel = 0
	f.Parent = parent
	return f
end

local function build(model: Model)
	if uis[model] then
		return
	end
	local townsfolk = model:GetAttribute("IsTownsfolk") == true
	if not townsfolk and model:GetAttribute("IsBot") ~= true then
		return
	end
	if not townsfolk and not SHOW_BOT_AWARENESS then
		return -- parked: bots carry no visible marker
	end
	local head = model:WaitForChild("Head", 5)
	if not head or not head:IsA("BasePart") then
		return
	end
	local gui = Instance.new("BillboardGui")
	gui.Name = "Awareness"
	gui.Size = UDim2.fromOffset(150, 110)
	gui.StudsOffsetWorldSpace = Vector3.new(0, if townsfolk then 2.0 else 4.0, 0)
	gui.MaxDistance = 80
	gui.AlwaysOnTop = false
	gui.ResetOnSpawn = false
	gui.Adornee = head
	gui.Enabled = false

	-- Badge: hard shadow, cream disc, rising fill, mark.
	local shadow = frame(gui, "Shadow", UDim2.fromOffset(34, 34), UDim2.new(0.5, -17, 0, 35), C.Outline)
	shadow.BackgroundTransparency = 0.55
	corner(shadow, 1)
	local badge = frame(gui, "Badge", UDim2.fromOffset(34, 34), UDim2.new(0.5, -17, 0, 32), C.Cream)
	badge.ClipsDescendants = true
	corner(badge, 1)
	stroke(badge, 3)
	local fill = frame(badge, "Fill", UDim2.new(1, 0, 0, 0), UDim2.fromScale(0, 1), C.Gold)
	fill.AnchorPoint = Vector2.new(0, 1)
	local mark = Instance.new("TextLabel")
	mark.Name = "Mark"
	mark.BackgroundTransparency = 1
	mark.Size = UDim2.fromScale(1, 1)
	mark.Text = "?"
	mark.TextSize = 26
	mark.FontFace = UiTheme.HeaderFont
	mark.TextColor3 = C.Cream
	mark.ZIndex = 3
	mark.Parent = badge
	textStroke(mark, 2.5)

	local ui: Ui = { gui = gui, badge = badge, fill = fill, mark = mark, townsfolk = townsfolk }
	if townsfolk then
		local speech = Instance.new("TextLabel")
		speech.Name = "Speech"
		speech.BackgroundColor3 = C.Cream
		speech.Size = UDim2.fromOffset(0, 24)
		speech.AutomaticSize = Enum.AutomaticSize.X
		speech.AnchorPoint = Vector2.new(0.5, 0)
		speech.Position = UDim2.new(0.5, 0, 0, 2)
		speech.TextSize = 16
		speech.FontFace = UiTheme.HeaderFont
		speech.TextColor3 = C.Outline
		speech.Visible = false
		speech.Parent = gui
		corner(speech, 0.45)
		stroke(speech, 2.5)
		local pad = Instance.new("UIPadding")
		pad.PaddingLeft, pad.PaddingRight = UDim.new(0, 10), UDim.new(0, 10)
		pad.Parent = speech
		ui.speech = speech

		local call = frame(gui, "Call", UDim2.fromOffset(84, 12), UDim2.new(0.5, -42, 0, 72), C.WoodDeep)
		corner(call, 0.5)
		stroke(call, 2)
		local callFill = frame(call, "Fill", UDim2.fromScale(0, 1), UDim2.fromScale(0, 0), C.Close)
		corner(callFill, 0.5)
		local callText = Instance.new("TextLabel")
		callText.Name = "Label"
		callText.BackgroundTransparency = 1
		callText.Size = UDim2.new(1, 40, 0, 14)
		callText.Position = UDim2.new(0, -20, 1, 2)
		callText.Text = "Calling the Rangers"
		callText.TextSize = 12
		callText.FontFace = UiTheme.BodyFont
		callText.TextColor3 = C.Cream
		callText.Parent = call
		textStroke(callText, 1.5)
		call.Visible = false
		ui.call, ui.callFill = call, callFill

		local name = Instance.new("TextLabel")
		name.Name = "Name"
		name.BackgroundTransparency = 1
		name.Size = UDim2.new(1, 0, 0, 14)
		name.Position = UDim2.new(0, 0, 1, -14)
		name.Text = tostring(model:GetAttribute("NpcName") or "")
		name.TextSize = 13
		name.FontFace = UiTheme.BodyFont
		name.TextColor3 = C.Cream
		name.Parent = gui
		textStroke(name, 1.5)
		ui.name = name
	end
	gui.Parent = model
	uis[model] = ui
	model.Destroying:Connect(function()
		uis[model] = nil
	end)
end

local function refresh()
	local t = workspace:GetServerTimeNow()
	local cam = workspace.CurrentCamera
	local camPos = if cam then cam.CFrame.Position else Vector3.zero
	for model, ui in uis do
		if not model.Parent then
			uis[model] = nil
			continue
		end
		local susp = tonumber(model:GetAttribute("Suspicion")) or 0
		local state = tostring(model:GetAttribute("VisionState") or "Idle")
		local alertUntil = tonumber(model:GetAttribute("AlertUntil")) or 0
		local alerted = state == "Alerted" or alertUntil > t
		local showBadge = susp > 0 or alerted or state == "Searching"
		ui.badge.Visible = showBadge
		;(ui.gui:FindFirstChild("Shadow") :: Frame).Visible = showBadge
		if showBadge then
			ui.fill.Size = UDim2.new(1, 0, if alerted or state == "Searching" then 1 else math.clamp(susp, 0.1, 1), 0)
			ui.fill.BackgroundColor3 = if alerted then C.Close elseif state == "Searching" then C.Info else C.Gold
			ui.mark.Text = if alerted then "!" else "?"
		end
		local any = showBadge
		if ui.townsfolk then
			local callMeter = tonumber(model:GetAttribute("CallMeter")) or 0
			local held = model:GetAttribute("HeldUp") == true
			local call, callFill = ui.call, ui.callFill
			if call and callFill then
				call.Visible = callMeter > 0
				callFill.Size = UDim2.fromScale(math.clamp(callMeter, 0, 1), 1)
				callFill.BackgroundColor3 = if held then C.Disabled else C.Close
				any = any or callMeter > 0
			end
			local speech = ui.speech
			if speech then
				local untilT = tonumber(model:GetAttribute("SpeechUntil")) or 0
				local on = untilT > t or held
				speech.Visible = on
				if on then
					speech.Text = if held then "Paws up!" else tostring(model:GetAttribute("SpeechText") or "")
				end
				any = any or on
			end
			local name = ui.name
			local head = ui.gui.Adornee
			if name and head and head:IsA("BasePart") then
				local near = SHOW_TOWNSFOLK_NAMES and (head.Position - camPos).Magnitude < 40
				name.Visible = near
				any = any or near
			end
		end
		ui.gui.Enabled = any
	end
end

function NpcAwarenessController.init()
	local function watch(folderName: string)
		task.spawn(function()
			local folder = workspace:WaitForChild(folderName, math.huge)
			if not folder then
				return
			end
			for _, m in folder:GetChildren() do
				if m:IsA("Model") then
					task.spawn(build, m)
				end
			end
			folder.ChildAdded:Connect(function(m: Instance)
				if m:IsA("Model") then
					task.spawn(build, m)
				end
			end)
		end)
	end
	watch("RuntimeNpcs")
	watch("RuntimeTownsfolk")
	local acc = 0
	RunService.Heartbeat:Connect(function(dt: number)
		acc += dt
		if acc < 0.1 then
			return
		end
		acc = 0
		refresh()
	end)
end

return NpcAwarenessController
