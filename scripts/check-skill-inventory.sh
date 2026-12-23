#!/bin/sh

set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$root"

expected='agent-concurrency
agent-handover
bounded-iteration
checking-claims
coordinating-agents
durable-project-memory
external-data-claims
measured-changes
project-agent-instructions
resource-safe-tooling
running-unattended
shipping-changes
token-efficiency
unslop
using-model-output-in-code
verify-in-the-real-thing
writing-to-shared-systems'

actual=$(
  find skills -mindepth 1 -maxdepth 1 -type d -exec basename {} \; |
    LC_ALL=C sort
)

if [ "$actual" != "$expected" ]; then
  printf '%s\n' 'Skill inventory mismatch.' >&2
  printf '%s\n%s\n' 'Expected:' "$expected" >&2
  printf '%s\n%s\n' 'Actual:' "$actual" >&2
  exit 1
fi

count=0
for skill in $expected; do
  if [ ! -f "skills/$skill/SKILL.md" ]; then
    printf 'Missing skills/%s/SKILL.md\n' "$skill" >&2
    exit 1
  fi
  count=$((count + 1))
done

printf 'Skill inventory OK: %s expected skills.\n' "$count"
