#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_NAME="${REPO_NAME:-phone-pc-hub}"

command -v git >/dev/null 2>&1 || { echo "git is required." >&2; exit 1; }
command -v gh >/dev/null 2>&1 || { echo "GitHub CLI (gh) is required. Install it first." >&2; exit 1; }
gh auth status >/dev/null 2>&1 || {
  echo "Authenticate first with: gh auth login" >&2
  exit 1
}

OWNER="$(gh api user --jq .login)"
FULL_NAME="$OWNER/$REPO_NAME"

if gh repo view "$FULL_NAME" >/dev/null 2>&1; then
  echo "Repository $FULL_NAME already exists; refusing to overwrite it." >&2
  exit 1
fi

cd "$PROJECT_DIR"
if [[ ! -d .git ]]; then
  git init
fi
git branch -M main
git add .
if ! git diff --cached --quiet; then
  git -c user.name="${GIT_AUTHOR_NAME:-$OWNER}" \
      -c user.email="${GIT_AUTHOR_EMAIL:-$OWNER@users.noreply.github.com}" \
      commit -m "Initial public release"
fi

gh repo create "$FULL_NAME" --public --source="$PROJECT_DIR" --remote=origin --push
echo "Published https://github.com/$FULL_NAME"
