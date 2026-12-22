---
paths:
  - "**/*.go"
  - "**/go.mod"
  - "**/go.sum"
---
# Go

- Use `goimports` only when the project already uses it.
- Run `-race` for changes affecting concurrent callers or shared state.
