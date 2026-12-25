#!/usr/bin/env bash
# Create a throwaway repo with one pile of mixed, staged changes for the demo.
#
# Usage: scripts/demo/setup.sh [directory]   (default: /tmp/shortlinks)
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
target="${1:-/tmp/shortlinks}"

if [ -e "$target" ]; then
    echo "$target already exists. Remove it or choose another directory." >&2
    exit 1
fi

mkdir -p "$target" "$here/../../docs/assets"
cp -R "$here/before/." "$target/"
printf '.hunknote/\n.tmp/\n__pycache__/\n' > "$target/.gitignore"
cd "$target"
git init --quiet
git config user.name "Demo"
git config user.email "demo@example.com"
git add -A
git commit --quiet -m "Initial version"

rm xml_export.py
cp -R "$here/after/." "$target/"
git add -A
echo "Demo repo ready in $target"
