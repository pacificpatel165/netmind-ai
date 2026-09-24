#!/usr/bin/env bash
# Applies srl1's e1-2/BGP underlay config via a live sr_cli session,
# working around a reproducible containerlab bug found live 2026-09-24
# (BACKLOG.md item 38, reopened): srl1's `startup-config:` (CLI-format
# lab/configs/srl1-bgp.cli) gets copied into the container, containerlab
# logs "All changes have been committed", but the file's own commands
# never actually land in /etc/opt/srlinux/config.json -- confirmed by
# grepping that file directly after a clean deploy and finding zero
# trace of it (no 192.168.99.x, no ebgp-peers, no autonomous-system).
# Reproduced twice, on two separate fresh `clab destroy --cleanup` +
# `clab deploy` cycles, same result both times -- not a one-off.
#
# This applies the exact same command sequence directly over sr_cli
# instead -- the same commands already proven to work when typed by
# hand (PROGRESS_LOG log 63-64, before this was ever converted to a
# startup-config file). Run non-interactively (`docker exec -i`, no
# `-t`) on purpose: pasting multiple lines into an *interactive* sr_cli
# session is a separate, already-known gotcha (drops everything but the
# first line) -- piping over stdin without a TTY avoids that class of
# problem, verified live before this script was wired into lab-up.sh.
#
# Idempotent: re-running this against an already-correctly-configured
# srl1 just re-commits the same values, no harm.
#
# Run after any `clab deploy` that (re)creates srl1. lab-up.sh calls
# this automatically; run directly if you ever deploy srl1 by hand,
# e.g. via `01-network-lab-environment.md` or `08`/`09`/`10`'s own
# lab-up.sh pointers.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONTAINER="clab-netmind-2node-srl1"
CONFIG_FILE="$SCRIPT_DIR/../lab/configs/srl1-bgp.cli"

if ! docker ps --format '{{.Names}}' | grep -qx "$CONTAINER"; then
  echo "== $CONTAINER is not running -- nothing to apply, skipping ==" >&2
  exit 0
fi

if [ ! -f "$CONFIG_FILE" ]; then
  echo "== $CONFIG_FILE not found -- check sync-to-lab.sh ran and the path is right ==" >&2
  exit 1
fi

echo "== Applying srl1's BGP/underlay config via sr_cli (containerlab startup-config workaround) =="

{
  echo "enter candidate"
  grep -v '^\s*#' "$CONFIG_FILE" | grep -v '^\s*$'
  echo "commit now"
} | docker exec -i "$CONTAINER" sr_cli

echo "== Verifying =="
docker exec "$CONTAINER" sr_cli -c "show network-instance default protocols bgp neighbor"
