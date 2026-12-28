local config = require("config")
local export = require("lib.export")
local trace = require("lib.trace")

-- Nothing is kept in `storage`: the process is thrown away after the run.
local first_tick

script.on_event(defines.events.on_tick, function(event)
  if not first_tick then
    first_tick = event.tick
    if config.mode == "export" then
      -- The whole export happens inside one event, so it is a consistent
      -- snapshot: no entity updates between the first record and the last.
      export.run(config)
    elseif config.mode == "charted" then
      export.charted(config)
    else
      trace.start(config)
    end
  end
  if config.mode == "trace" then
    trace.sample(config, event.tick - first_tick)
  end
end)
