# Design: connect agents

## Decisions

### An access token, not a pair of keys

Decided with the user on 2026-12-25. The first idea was a client id with a public and a private key. MCP
has an extension for it, but the connectors of Claude do not support an agent that connects by itself
with keys. They do accept a fixed token sent in a header, and so does Claude Code.

OAuth, where the user signs in and approves each agent, would give tokens that expire, but needs a
login, which the application does not have. It can be added later: the list of agents stays the same.

### A valid token opens every tool

Decided with the user on 2026-12-25. There is no login, and no permissions per agent: whoever has a
valid token can call whatever the MCP server exposes. What agents can do is decided once, by choosing
the tools.

### What is kept of a token

A token is `patrimonio_` followed by 32 random bytes in text. Only its SHA-256 is stored: the token
cannot be read back from the database or a backup. A slow hash, as for passwords, is not needed for a
value that cannot be guessed.

The client id, such as `claude-code-7f3a`, comes from the name and is not secret. It tells apart two
agents of the same name.

### The web API recognizes the tokens

The MCP server sends each token it receives to the API, which answers with the agent or refuses it. The
MCP server keeps no copy, so a revoked token stops working at the next request. The alternative, giving
the MCP server access to the database, would make it a second program that writes to it.

### Revoking deletes

A revoked agent leaves the list. There is nothing else to keep about it yet: this is to be decided again
once agents can change data, as what they did should then stay traceable.

### Last use, to the minute

The time of the last use is saved at most once a minute per agent, to not write on every request.

### Only this computer, for now

The MCP server listens on `127.0.0.1` unless told otherwise, and refuses requests that a web page makes
from a browser. Nothing in it assumes that agents are local: opening it to Claude on the web is a matter
of deployment, plus accepting the public address.

## Risks

- **Agents are meant to use the MCP server, but nothing on this computer forces them to.** The API has no
  authentication, and the database is a file, so an agent that can run commands could reach both
  directly. Accepted: this is already so today, for any program on this computer.
- **Whoever opens the settings can add an agent.** This is already so for everything else in the web
  client.
- **A leaked token opens every tool until it is revoked.** The last use is shown to help notice it.
- **What an agent reads is sent to the company that runs it.** To be kept in mind when choosing the
  tools.
