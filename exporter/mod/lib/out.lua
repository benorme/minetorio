-- Buffered append-only writers over helpers.write_file.
local out = {}

local FLUSH_BYTES = 1024 * 1024
local json = helpers.table_to_json

function out.writer(path)
  local w = { path = path, buf = {}, n = 0, bytes = 0, lines = 0 }
  helpers.write_file(path, "", false)

  function w:flush()
    if self.n > 0 then
      helpers.write_file(self.path, table.concat(self.buf, "\n", 1, self.n) .. "\n", true)
      self.buf, self.n, self.bytes = {}, 0, 0
    end
  end

  function w:raw(line)
    self.n = self.n + 1
    self.buf[self.n] = line
    self.bytes = self.bytes + #line
    self.lines = self.lines + 1
    if self.bytes >= FLUSH_BYTES then self:flush() end
  end

  function w:put(record) self:raw(json(record)) end

  return w
end

function out.document(path, record)
  helpers.write_file(path, json(record), false)
end

-- How far it all is, for whoever waits: a file that holds a number from 0 to 1.
local path, total, done, told

function out.expect(to, work)
  path, total, done, told = to, math.max(work, 1), 0, -1
end

function out.did(work)
  done = done + work
  local now = math.floor(500 * done / total)
  if now > told then
    told = now
    helpers.write_file(path, string.format("%.3f", math.min(done / total, 1)), false)
  end
end

return out
