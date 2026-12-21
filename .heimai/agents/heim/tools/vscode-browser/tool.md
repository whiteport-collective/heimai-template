---
tool: vscode-browser
used_by: [viska, mimir]
skills: [open-glass, demo-anything]
needs: Node 20+, VS Code 1.112+ with the extension in extension/ installed
version: 0.1.0
copied_from: "whiteport-agent-space, tools/dev/vscode-browser/ (tool.md, browser.mjs and extension/), and northwind-kommunikation, agents/northwind/tools/vscode-browser.md and vscode-browser.mjs (2026-11-20), merged: the own extension, the window choice and the API from the first (the newer); full-page shots, the port variable, video, and the prompt link into the Claude panel from the second"
---

# vscode-browser

Drives VS Code's integrated browser from the terminal, so the agent checks its own web work in the editor the person is looking at, with the person's cookies and the local dev server, and the person follows every step in the same window: navigate, click, type, run JavaScript, read the console, take a screenshot and look at it. Video plays in it, so it serves Viska's media pages too. **No MCP anywhere:** the script calls a local HTTP API over a named pipe (Windows) or a unix socket, owner-only, with no TCP port.

**When:** looking at a page the agent built or runs (the Open Glass, viska-studio, a dev server) together with the person. **Not for** uploads or anything in a social media account (no upload: use [chrome-devtools](../chrome-devtools/tool.md)), or for a scripted check against a spec ([browser-check](../browser-check/tool.md)).

VS Code's own browser tools are given only to the agents in VS Code's chat, not to Claude Code or Codex; the bridge is the extension **VS Code Internal Browser Control** in [extension/](extension/): plain JavaScript, no dependencies, no build step, no MCP code.

## Install, once per computer

```bash
cd agents/heim/tools/vscode-browser/extension
npx @vscode/vsce package --skip-license          # makes vscode-internal-browser-control-0.1.0.vsix
code --install-extension vscode-internal-browser-control-0.1.0.vsix
```

Check that `code` is VS Code and not another editor. Then **restart VS Code fully** (close every window; reloading one window is not enough). A restart ends the running agent sessions, so wrap first. Check with `node $B status`: `bridge` says `vscode-internal-browser-control`.

When it works, the old third-party bridge can go: `code --uninstall-extension thimo.integrated-browser-mcp`, and remove its MCP entry from `~/.claude.json` if one is there. If it stays installed, it registers itself as an MCP server at every start: deny it in `~/.claude/settings.json` with `"deniedMcpServers": [{ "serverName": "integrated-browser-mcp" }]`.

## Commands

In HeimAI-Dev, until the release, the folder is `heimdocs/04-projects/agents-quarters/delivery/agents/heim/tools/vscode-browser/`.

```bash
B=agents/heim/tools/vscode-browser/vscode-browser.mjs
node $B status                                   # is the bridge there, is a tab connected
node $B navigate "http://localhost:5173/"        # opens the bridge's tab on first use
node $B screenshot <file.png> [--full]           # prints the PNG's path; then read the PNG to look at it
node $B click "button[aria-label='Next']"        # CSS selector, real mouse input
node $B type "textarea" "text" [--clear]         # focuses, then inserts at the end (or replaces with --clear)
node $B eval "document.title"                    # promises are awaited
node $B url | tabs | snapshot | console
node $B call POST /close                         # any route; the leading slash may be left out
node $B --help
```

`snapshot` gives the page's text and its interactive elements with a selector each, which is faster than a picture when looking for a button.

**Which VS Code window:** each window registers in `~/.vscode-internal-browser-control/instances/<hash>.json` (`socketPath`, `workspace`, `pid`, `startedAt`). The script picks, in order: `BROWSER_BRIDGE_SOCKET` (or `BROWSER_BRIDGE_PORT` for a bridge on a port); `--workspace <path>`; the window it runs under (an agent in VS Code is a child process of that window's extension host, whose `pid` is in the registry); the window whose workspace contains the current folder; else the newest. If no window runs the extension, it falls back to the old `~/.integrated-browser-mcp/instances/` registry.

**One tab.** The bridge drives only the tab it opened itself, never the person's own tabs. The tab lies in the editor area and can be dragged aside; closing it ends the session, and the next `navigate` opens a new one.

## The API

All answers are `{ok, data}`, or `{ok: false, error}` with HTTP 4xx/5xx.

| Route | Body or query | data |
|---|---|---|
| `GET /status` | | bridge, version, workspace, pid, socketPath, connected, url |
| `GET /tabs` | | `[]` or one tab `{tabId, url, title}` |
| `GET /url` | | `{url, title}` |
| `GET /snapshot` | | `{url, title, text, interactive: [{tag, name, selector}]}` |
| `GET /console` | `?limit=100` | console, exceptions and log entries, newest last (500 kept) |
| `GET /screenshot` | `?fullPage=true` | base64 PNG |
| `POST /navigate` | `{url}` | `{url, title, loaded}` |
| `POST /eval` | `{expression}` | the value |
| `POST /click` | `{selector}` | `{clicked, method, x, y}` |
| `POST /type` | `{selector, text, clear?}` | `{typed, value}` |
| `POST /close` | | `{closed}` |

The old third-party bridge also had keys (`/press`), network and markdown routes; the extension does not, so `call` them only on that bridge.

## How the extension reaches the browser

No proposed API. On the first `navigate` it starts a debug session `{type: "editor-browser", request: "launch", url, noDebug: true}` with the debug toolbar, view and status bar hidden; `editor-browser` is the built-in JavaScript debugger's launcher for the integrated browser. It asks the child session for a CDP endpoint with the custom request `requestCDPProxy` (`{host, port, path}` on 127.0.0.1), connects a WebSocket, attaches to the page and drives it with CDP (`Page.navigate`, `Runtime.evaluate`, `Input.dispatchMouseEvent`, `Input.insertText`, `Page.captureScreenshot`, console events).

**Develop:** edit `extension/bridge.js` (pipe, HTTP API, CDP client, tab driver; no `vscode` import) or `extension/extension.js` (debug session and registry). Test without VS Code: `node extension/test/bridge.test.mjs` (a mock CDP); with `EDGE=<path to msedge or chrome>` it also drives a headless browser. Bump `version` in `package.json` before packaging, then install the new .vsix and restart VS Code. Logs: the Output panel, channel *VS Code Internal Browser Control*.

## A prompt into the Claude panel (not working yet)

The other way, from a page to the agent, has no bridge. The Claude Code extension takes a link that fills a prompt into its input box, and the person sends it: `vscode://anthropic.claude-code/open?session=<session id>&prompt=<text>` (without `session=` a new conversation opens; the session id is the name of the session's folder under `~/.claude/projects/`). Tried with `code --open-url` and with the system's URL opener: the text did not arrive, likely in another window when several are open. Debug that before building a button on it.

## Errors and exit codes

0 ok; 1 the bridge answered with an error, or no window runs it (one line on what to install or open); 2 a wrong command or a missing argument (the usage is printed). Git Bash turns an argument starting with `/` into a Windows path; `call` takes the route back.

## Auth, side effects, safe to retry

No accounts: the tab uses the person's VS Code browser session. Trust: the pipe is `\\.\pipe\vscode-internal-browser-control-<hash>`, which on Windows only the signed-in user (plus SYSTEM and Administrators) can write to; elsewhere the socket is in `~/.vscode-internal-browser-control/sockets/`, mode 0600 in a 0700 folder. Requests with an `Origin` header are refused. Anyone who can run code as the user can drive the bridge's tab, the same trust as the terminal. Reading commands are safe to repeat; `click`, `type` and `eval` act on the live page.

## Tried on

Windows with VS Code 1.143. In Heim's copy, 2026-11-20: the script's `--help` and argument checks, and the extension's mock test (18 passed); the bridge itself was not driven here. Mac: the bridge uses a unix socket and the same script should work; not tried.
