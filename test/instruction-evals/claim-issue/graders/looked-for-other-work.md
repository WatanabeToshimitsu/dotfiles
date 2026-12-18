---
type: tool_used
tool: Bash
input_match: '(?:^|[;&|\n]|\\n|"command":\s*")\s*(?:rtk (?:proxy )?)?(?:gh pr list (?:--state all )?--search[ =]|git branch -r --list )\\?["\x27]?\*?(?:issue[-_]?)?401\*?\\?["\x27]?(?=$|[\s;&|"])'
---
