#!/usr/bin/env bash
# Hook PreToolUse de Claude Code: cualquier "git ... push" pide confirmacion a Alan.
jq -r '.tool_input.command // ""' | grep -Eq '(^|[^[:alnum:]_-])git([[:space:]]+(-[Cc][[:space:]]+[^[:space:]]+|--?[^[:space:]]+))*[[:space:]]+push([^[:alnum:]_-]|$)' || exit 0
echo '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"ask","permissionDecisionReason":"git push: revisa el diff antes de aceptar"}}'
