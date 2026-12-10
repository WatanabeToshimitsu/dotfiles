#!/bin/bash
# README.md is a short overview. Updates replace or remove text instead of growing it.
set -euo pipefail

readme=${1:-"$(dirname "$0")/../README.md"}
max_lines=51
max_bytes=3054

lines=$(wc -l < "$readme" | tr -d ' ')
bytes=$(wc -c < "$readme" | tr -d ' ')
if [ "$lines" -gt "$max_lines" ] || [ "$bytes" -gt "$max_bytes" ]; then
  echo "README.md has $lines lines and $bytes bytes; the limit is $max_lines lines and $max_bytes bytes." >&2
  echo "Replace or remove text instead of adding it." >&2
  exit 1
fi
echo "readme size: ok ($lines/$max_lines lines, $bytes/$max_bytes bytes)"
