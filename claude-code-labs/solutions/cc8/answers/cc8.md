ci-permission-mode: dontAsk
ci-rationale: Nobody is present to answer prompts, so dontAsk denies anything not pre-approved by the allow list instead of hanging, and bypassPermissions would remove every guardrail.
centrally-enforced: Managed settings set deny rules, block bypassPermissions, require the approved hooks and restrict which MCP servers can run.
left-to-teams: Team commands, skills, CLAUDE.md content, path rules and extra allow rules inside the central limits.
human-ownership: A named human reviewer must approve every pull request, so the author stays accountable for AI-generated code.
