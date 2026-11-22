#!/usr/bin/env bash
set -euo pipefail

# Consomme stdin et renvoie toujours {} sur stdout conformément au contrat PostToolUse
cat >/dev/null || true
printf '{}\n'
