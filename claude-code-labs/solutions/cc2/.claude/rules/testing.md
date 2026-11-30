---
paths: ["**/*.test.tsx"]
---
# Testing conventions

- Use React Testing Library; query by role or text, never by class name.
- One behaviour per test, named "does X when Y".
- No snapshot tests for components with dynamic data.
