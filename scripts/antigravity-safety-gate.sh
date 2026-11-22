#!/usr/bin/env bash
set -euo pipefail

INPUT="$(cat)"
CMD="$(printf '%s' "$INPUT" | jq -r '.toolCall.args.CommandLine // empty' 2>/dev/null || true)"

if printf '%s' "$CMD" | grep -Eiq '(rm[[:space:]]+-rf|git[[:space:]]+push[[:space:]]+--force|DROP[[:space:]]+DATABASE)'; then
  printf '{"decision": "deny", "reason": "Commande destructrice bloquée"}\n'
else
  printf '{"decision": "allow"}\n'
fi
