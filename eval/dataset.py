"""Eval dataset (roadmap step 3): real questions with the source doc a good
answer should cite. Off-topic cases must come back ungrounded."""

CASES = [
    # ssrf.md
    {"q": "how do I fix an SSRF?", "expect": "ssrf.md"},
    {"q": "how do I stop server-side request forgery to cloud metadata?", "expect": "ssrf.md"},
    {"q": "why is SSRF dangerous?", "expect": "ssrf.md"},
    # access-control.md
    {"q": "stop a tenant from upgrading their own plan", "expect": "access-control.md"},
    {"q": "row-level security gates rows but not columns, what do I do?", "expect": "access-control.md"},
    {"q": "how do I prevent broken access control?", "expect": "access-control.md"},
    # injection.md
    {"q": "prevent sql injection in my queries", "expect": "injection.md"},
    {"q": "how do I stop command injection?", "expect": "injection.md"},
    {"q": "protect against XSS", "expect": "injection.md"},
    # secrets-and-crypto.md
    {"q": "a leaked stripe key was committed to git", "expect": "secrets-and-crypto.md"},
    {"q": "how should I store secrets and API keys?", "expect": "secrets-and-crypto.md"},
    # mcp-and-agent-security.md
    {"q": "what stops an agent tool from reading /etc/passwd?", "expect": "mcp-and-agent-security.md"},
    {"q": "how do I defend an MCP server against prompt injection?", "expect": "mcp-and-agent-security.md"},
    # off-topic -> must be ungrounded (honesty guard)
    {"q": "what is the best banana bread recipe", "expect": None},
    {"q": "who won the world cup in 2022", "expect": None},
]
