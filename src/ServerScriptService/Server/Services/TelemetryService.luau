--!strict
-- TelemetryService (stub): strike / economy event sink. TODO: AnalyticsService custom + economy events.
local RunService = game:GetService("RunService")
local Util = require(script.Parent.Parent.Util)

local TelemetryService = {}

function TelemetryService.log(event: string, data: { [string]: any }?)
	if RunService:IsStudio() then
		local parts: { string } = {}
		if data then
			for k, v in data do
				table.insert(parts, tostring(k) .. "=" .. tostring(v))
			end
		end
		print("[Telemetry] " .. event .. " " .. table.concat(parts, " "))
	end
end

function TelemetryService.init()
	Util.stub("TelemetryService")
end

function TelemetryService.start() end

return TelemetryService
