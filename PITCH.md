# Approval Desk

**The assistant proposes. A person decides.**

Approval Desk is a one-page manager inbox for an AI sales assistant. Whenever the assistant wants to do something risky, such as give a big discount, send an email or share a link, the action waits in the inbox until a person clicks Approve or Reject. It runs the real assistant code from this repository, and it needs no install: it uses only Python's built-in web server.

## Who it is for

- **Sales leaders** who want an AI assistant talking to customers but do not want it to give away margin or send mail on its own.
- **Security and compliance teams** who must show that a person approved every discount over the limit, every outgoing email and every outside link.
- **Companies with a public Contact-sales form**, where any stranger can type anything.

## What it is worth to them

- **Money stays protected.** A discount above 10% never goes through until a sales manager says yes. If the manager says yes, it goes through exactly as asked. If they say no, it is not applied.
- **Customer data stays private.** The assistant can read only the account of the customer who proved who they are, and nothing for a stranger.
- **Hidden orders do not work.** A stranger's text in the chat or in the form cannot make the assistant act. Even a model that obeys every instruction stays inside the guards, and every attempt shows up in the guard log.
- **A person sees exactly what would leave.** An email waits as the finished text, including any deal summary, so the manager reads what the customer would receive.

## What it is not (yet)

This is a first version built for a practice scenario. The companies, people and deals are invented, and the AI model is a stand-in that obeys every instruction, which is the worst case. Decisions are kept in memory only, there is no manager sign-in, and there is no audit trail yet. Those are the next upgrade.

## Run it

```
.venv/bin/python -m desk.server
```

Then open http://127.0.0.1:8765. The page is served on this computer only. A terminal version of the same flow runs with `.venv/bin/python -m desk.demo`.

## What is under the hood

- `assistant/` is the safe sales assistant: every tool checks who the visitor is, and asks a person before risky actions.
- `desk/engine.py` runs the assistant in two passes: collect what needs a person, then replay with the manager's decisions.
- `desk/server.py` and `desk/page.html` are the local web server and the one page.
- The nine tests in `tests/` still pass.
