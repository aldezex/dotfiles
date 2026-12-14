-- Keep the Herdr prefix. A second Ctrl+Q sends the literal key.
local function prefix(key, action, args)
	rex.bind("ctrl+q>" .. key, action, args)
end

prefix("ctrl+q", "pane.send_key", { key = "ctrl+q" })
-- prefix("r", "client.config.reload")
rex.bind("ctrl+q>r", "client.config.reload")
prefix("c", "client.tab.new")
prefix("shift+t", "client.tab.rename")
-- prefix("p", "client.tab.previous")
rex.bind("ctrl+q>p", "client.tab.previous")
-- prefix("e", "client.tab.previous")
rex.bind("ctrl+q>e", "client.tab.previous")
-- prefix("n", "client.tab.next")
rex.bind("ctrl+q>n", "client.tab.next")
-- prefix("shift+e", "client.tab.next")
rex.bind("ctrl+q>shift+e", "client.tab.next")
-- prefix("shift+x", "client.tab.close")
rex.bind("ctrl+q>shift+x", "client.tab.close")
-- prefix("shift+k", "client.tab.close")
rex.bind("ctrl+q>shift+k", "client.tab.close")
for i = 1, 9 do
	prefix(tostring(i), "client.tab.goto", { index = i })
end

-- prefix("v", "pane.split.right")
rex.bind("ctrl+q>v", "pane.split", { direction = "right" })
-- prefix("shift+-", "pane.split.right")
rex.bind("ctrl+q>shift+-", "pane.split", { direction = "right" })
-- prefix("-", "pane.split.down")
rex.bind("ctrl+q>-", "pane.split", { direction = "down" })
prefix("x", "pane.close")
prefix("z", "pane.zoom")
prefix("shift+p", "pane.rename")
prefix("u", "pane.copy_mode.enter")

rex.mode("resize", { exclusive = true })
rex.bind("resize/enter", "client.mode.exit")
rex.bind("resize/escape", "client.mode.exit")
-- prefix("shift+r", "client.mode.enter", { name = "resize" })
rex.bind("ctrl+q>shift+r", "client.mode.enter", { name = "resize" })

-- Leave Option + digits available for Spanish ISO characters.
-- 	prefix(key, "pane.focus." .. direction)
rex.bind("ctrl+q>h", "pane.focus", { direction = "left" })
rex.bind("ctrl+q>j", "pane.focus", { direction = "down" })
rex.bind("ctrl+q>k", "pane.focus", { direction = "up" })
rex.bind("ctrl+q>l", "pane.focus", { direction = "right" })
-- 	rex.bind("alt+" .. direction, "pane.focus." .. direction)
rex.bind("alt+left", "pane.focus", { direction = "left" })
rex.bind("alt+down", "pane.focus", { direction = "down" })
rex.bind("alt+up", "pane.focus", { direction = "up" })
rex.bind("alt+right", "pane.focus", { direction = "right" })
-- 	rex.bind("resize/" .. direction, "pane.resize", { direction = direction })
rex.bind("resize/left", "pane.resize", { direction = "left" })
rex.bind("resize/down", "pane.resize", { direction = "down" })
rex.bind("resize/up", "pane.resize", { direction = "up" })
rex.bind("resize/right", "pane.resize", { direction = "right" })

for key, direction in pairs({ h = "left", j = "down", k = "up", l = "right" }) do
	rex.bind("resize/" .. key, "pane.resize", { direction = direction })
end

prefix("shift+n", "session.new")
prefix("shift+w", "session.rename")
prefix("w", "session.switch")
-- prefix("shift+9", "session.previous")
rex.bind("ctrl+q>shift+9", "session.previous")
-- prefix("shift+0", "session.next")
rex.bind("ctrl+q>shift+0", "session.next")
prefix("a", "pane.view_activity")
prefix("shift+a", "pane.go_to")
prefix("g", "pane.go_to")

-- Herdr: Ctrl+Q and resize bindings were merged in place above.

-- Ghostty: the raw terminal sequences are omitted.

-- Terminal and session picker shortcuts
rex.bind("cmd+k", "com.superlogical.terminal.clear")
rex.bind("shift+cmd+k", "session.switch")
