#!/usr/bin/env bash
# Fails when an em dash (U+2014) appears in tracked or new text files (constitution XIV).
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

paths=(app components lib messages services/api/app docs specs contracts .agent/docs)
existing=()
for p in "${paths[@]}"; do [[ -e "$p" ]] && existing+=("$p"); done

hits=$(git ls-files -z --cached --others --exclude-standard -- "${existing[@]}" \
  | xargs -0 grep -nI $'\xe2\x80\x94' 2>/dev/null || true)

if [[ -n "$hits" ]]; then
  echo "Em dashes (U+2014) are not allowed (constitution XIV):"
  echo "$hits"
  exit 1
fi
echo "No em dashes found."
