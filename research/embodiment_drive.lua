-- CLI adapter to the actual, pinned Luanti pure kinematic drive module.
-- No engine, world, network or actuator authority.
local drive = dofile(arg[1])
local op = arg[2]
local p = {x=assert(tonumber(arg[3])), y=0, z=assert(tonumber(arg[4]))}
local yaw = assert(tonumber(arg[5]))
local goal = {x=assert(tonumber(arg[6])), y=0, z=assert(tonumber(arg[7]))}
if op ~= "observe" then
    local q, y = drive.advance(p, yaw, op)
    assert(q, y)
    p, yaw = q, drive.wrap(y)
end
local o = assert(drive.observe(p, yaw, goal))
io.write(string.format("%.17g %.17g %.17g %.17g %.17g\n", p.x, p.z, yaw, o.distance, o.bearing))
