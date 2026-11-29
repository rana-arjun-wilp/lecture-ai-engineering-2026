# Lecture 6: Solution

## Exercise

**STEP 1 — Tool name (mcp_agent `--list-tools`):**
- `glossary_search_glossary`

The agent started the glossary server by command and received 1 tool. The name follows the `{server-name}_{function-name}` pattern — `glossary` from the config key, `search_glossary` from the function in `app/tools.py`.

**Comparison with `app.agent --list-tools` (Lecture 5):**
- `app.agent` shows `search_materials` (the RAG tool, registered directly in `agent.py`)
- `app.mcp_agent` shows `glossary_search_glossary` (the same glossary function, now published via MCP server)

Both reach the model as the same `{name, description, args}` structure — the model cannot see whether a tool is local or from an MCP server.

---

**STEP 2 — `[tool call]` (glossary question):**
```
[tool call]   glossary_search_glossary({'query': '3 levels'})
[tool return] glossary_search_glossary -> 用語集に「3 levels」は見つかりませんでした。…
[usage] 入力 626 tokens / 出力 53 tokens / モデル応答 2 回
```

---

**STEP 3 — `[tool call]` (fetch server, MCP site summary):**
```
[tool call]   fetch_fetch({'url': 'https://modelcontextprotocol.io/'})
```
The agent fetched the MCP homepage and returned a 3-line Japanese summary. The fetch server ran inside the local environment (started by `uvx`), not on a remote server.

---

**STEP 4 — `[tool call]` (AWS Knowledge server):**
```
[tool call]   aws_aws___search_documentation({'topics': ['general'], 'search_phrase': 'Amazon S3 versioning overview'})
```
Unlike STEP 3, the AWS server was connected by URL — it runs on AWS infrastructure. The question content was sent to AWS servers.

---

**Key observations:**

- `command` vs `url` in the config controls where the server runs: `command` = starts locally, `url` = connects to external
- The model sees all tools from all servers in the same format — it cannot distinguish local tools from remote MCP tools
- Adding a server in STEP 3 and STEP 4 required only editing `app/mcp_servers.json` — no agent code changes

---

## Homework

**Levels completed: Basic, Implementation, and Advanced**

---

### Basic — Published `get_lecture_summary` on the MCP server

**What was done:** Added one line to `app/mcp_server.py` below the TODO:
```python
server.tool()(tools.get_lecture_summary)
```

**Result:** Without any change to `app/mcp_agent.py` or `app/mcp_servers.json`, the tool appeared in the list:
```
モデルに見えているツール: 2 個
[glossary_search_glossary]
[glossary_get_lecture_summary]
```

Question: "What do we learn in Lecture 2?"
```
[tool call]   glossary_get_lecture_summary({'lecture': 2})
[tool return] glossary_get_lecture_summary -> # 第2回 ファインチューニングとLoRA ...
```

**Key point confirmed:** The agent fetches the tool list from the server on every startup — so publishing a new tool on the server side is immediately available to any MCP client without code changes on the agent side. This is the core benefit of MCP.

All 21 tests pass.

---

### Implementation — Added `make_quiz` with out-of-range error handling

**What was done:** 
1. Added `make_quiz(lecture: int)` to `app/tools.py` — returns a random quiz question from the glossary for the given lecture. When the lecture has no terms, returns a clear JSON error message with the list of available lectures.
2. Published it in `app/mcp_server.py`: `server.tool()(tools.make_quiz)`

**Out-of-range test** (`--trace "Create a quiz for Lecture 99."`):
```
[tool call]   glossary_make_quiz({'lecture': 99})
[tool return] glossary_make_quiz -> {"error": "No terms found for lecture 99. Available lectures with terms: [1, 2, 3, 4, 6]"}
```

The model received the error message and responded helpfully:
> 第99回は講座の範囲外となっており、用語集には登録されていません（現在用語集に登録されているのは、第1〜4回および第6回です）。

**Key observation:** The error message returned by the tool travels through the MCP protocol as a normal tool return value and reaches the model as text. The model incorporated the available-lectures list directly into its response — meaning a clear, structured error message is more useful than an exception, since the model can pass the information to the user.

All 21 tests pass.

---

### Advanced — MCP configuration in Claude Code

**Checked on:** 2026-11-29
**Reference:** https://code.claude.com/docs/en/mcp.md and https://code.claude.com/docs/en/mcp-quickstart.md

---

**Where configuration is stored:**

Claude Code stores MCP servers in two files and three scopes:

| Scope | File | Applies to |
|-------|------|-----------|
| Local (default) | `~/.claude.json` | Current project only |
| Project | `.mcp.json` in project root | Current project, shared via version control |
| User (global) | `~/.claude.json` (top-level key) | All projects |

Servers can also be added via CLI: `claude mcp add --transport http server-name URL`

**Comparison with `app/mcp_servers.json`:**

| Aspect | `app/mcp_servers.json` (course) | Claude Code (`.mcp.json` / `~/.claude.json`) |
|--------|--------------------------------|----------------------------------------------|
| Root key | `"mcpServers"` | `"mcpServers"` (same) |
| Command server key | `"command"` + `"args"` | `"command"` + `"args"` (same) |
| URL server key | `"url"` | `"url"` (same) |
| Transport type | Implicit (command vs url) | Explicit `"type": "stdio"` / `"http"` / `"sse"` / `"ws"` |
| Scope | Single file, single scope | 3 scopes (local / project / user) |
| Variable expansion | Not supported | `${VAR:-default}` in URLs, args, env, headers |
| Timeout per server | Not supported | `"timeout": 600000` (ms) |
| Lazy loading | Not supported | `"alwaysLoad": false` |
| CLI management | Manual JSON editing | `claude mcp add/remove/list/get` |

**Key differences:**

1. **Same base format**: The `"mcpServers"` root key and `"command"`/`"url"` structure are identical. The course `app/mcp_servers.json` could be dropped into Claude Code's `.mcp.json` with minimal changes (adding `"type"` fields).

2. **Scoping**: The course project has one global config file for the application. Claude Code distinguishes project-scoped (committed to repo, shared with team) from user-scoped (personal, all projects). This matters for tools with API keys — a user would keep their personal API-key-based servers in `~/.claude.json`, not in a team repo.

3. **Variable expansion**: Claude Code supports `${VAR}` syntax in config fields, so API keys don't have to be hardcoded. The course config relies on environment variables set outside the JSON.

4. **Transport type field**: The course config infers the transport from whether `"command"` or `"url"` is present. Claude Code makes it explicit with `"type"`. This is cleaner for cases where both could theoretically be present.

5. **Lazy loading**: Claude Code can defer loading a server until it is actually needed (`"alwaysLoad": false`). The course project loads all servers on every agent startup.
