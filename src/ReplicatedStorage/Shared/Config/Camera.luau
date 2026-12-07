--!strict
-- Camera config (owner feedback #3, 2026-12-07): over-the-shoulder third person for everyone, everywhere.
-- Reverses feedback #2 B6 (locked first person). The old first-person path is parked, not deleted:
-- FirstPerson = true brings back LockFirstPerson (RoleService) + own paws (FirstPersonController) and turns the
-- shoulder camera off. Read by RoleService (server: CameraMode + zoom limits) and ShoulderCameraController /
-- CursorController (client).
local Camera = {}

Camera.FirstPerson = false -- parked B6 path; true = locked first person again

-- Zoom (studs from the pivot behind the head). The server writes these to Player.CameraMin/MaxZoomDistance.
Camera.MinZoom = 8
Camera.MaxZoom = 14
Camera.DefaultZoom = 10
Camera.ZoomStep = 1.5         -- per mouse-wheel notch
Camera.ZoomLerp = 12          -- per second, toward the wanted zoom

-- Shoulder framing: the camera sits over the right shoulder, so the critter is a little left of centre.
Camera.ShoulderX = 3.0        -- studs right of the pivot (camera space); 2.2 sat the critter too close to centre
Camera.ShoulderY = 0.5        -- studs above the pivot (camera space)
Camera.PivotUp = 0.8          -- pivot = head + this (+ Humanoid.CameraOffset, so hit shake still works)

-- Look limits and speeds.
Camera.PitchMin = -70         -- degrees (looking down)
Camera.PitchMax = 55          -- degrees (looking up)
Camera.MouseSens = 0.0032     -- radians per pixel, times Roblox's own mouse sensitivity setting
Camera.TouchSens = 0.0065     -- radians per pixel of finger drag
Camera.GamepadSpeed = 3.6     -- radians per second at full right stick
Camera.GamepadDeadzone = 0.15

-- Character facing (shift-lock style): turn the body to the camera's heading.
--  PC with the mouse locked: always (aiming). Touch / gamepad: while moving.
Camera.TurnSpeed = 14         -- per second (exponential), 0 = snap

-- Collision: the camera pulls in in front of walls and comes back out slowly.
Camera.CollisionRadius = 0.45
Camera.PushOutLerp = 6        -- per second

-- PC shift lock (owner 2026-12-07: "click alt to switch on and off of shift lock"). On = mouse locked to the
-- centre with the ring cursor, body faces the camera. Off = normal mouse, hold right mouse button to orbit, body
-- turns only while moving. Tap either Alt key to toggle; Settings has the same switch. Menus free the mouse anyway.
Camera.ShiftLockDefault = true
Camera.ShiftLockKeys = { Enum.KeyCode.LeftAlt, Enum.KeyCode.RightAlt }

-- Touch drags that start here belong to the thumbstick, never to the camera (fractions of the screen).
Camera.ThumbZone = { maxX = 0.4, minY = 0.45 }

return Camera
