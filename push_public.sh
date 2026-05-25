#!/bin/bash
# One-shot: init git, create public GitHub repo, push, set description + topics.
set -e

cd "$(dirname "$0")"
echo "━━━ pwd: $(pwd) ━━━"

# 1. Confirm gh auth
echo ""
echo "━━━ 1. Verifying gh CLI ━━━"
gh auth status 2>&1 | head -5

# Get GitHub username
GH_USER=$(gh api user --jq .login)
echo "GitHub user: $GH_USER"

REPO_NAME="bitcoin-tax-tools"
REPO_DESC="Free, open-source Bitcoin tax tools: FIFO/LIFO/HIFO cost basis, Form 8949 export, tax-loss harvest auditor. No signup, no data uploaded. Built by Exit Velocity."

# 2. Init git
echo ""
echo "━━━ 2. Initializing git ━━━"
if [ -d ".git" ]; then
    echo "  git already initialized"
else
    git init -b main
    echo "  ✓ initialized with default branch 'main'"
fi

# 3. Configure git identity if not set
if ! git config user.email > /dev/null 2>&1; then
    git config user.email "justintkrebs@gmail.com"
    git config user.name "Justin Krebs"
    echo "  ✓ git identity set"
fi

# 4. Add + commit
echo ""
echo "━━━ 3. Staging + committing ━━━"
git add .
if git diff --cached --quiet; then
    echo "  nothing to commit (already up to date)"
else
    git commit -m "Initial public release — Bitcoin tax tools (FIFO/LIFO/HIFO + TLH auditor)" || true
    echo "  ✓ committed"
fi

# 5. Create the public repo via gh CLI
echo ""
echo "━━━ 4. Creating public GitHub repo ━━━"
if gh repo view "$GH_USER/$REPO_NAME" > /dev/null 2>&1; then
    echo "  ⚠ Repo $GH_USER/$REPO_NAME already exists — will push to it"
    REPO_URL="https://github.com/$GH_USER/$REPO_NAME"
    git remote remove origin 2>/dev/null || true
    git remote add origin "$REPO_URL.git"
    git branch -M main
    git push -u origin main
else
    gh repo create "$REPO_NAME" \
        --public \
        --description "$REPO_DESC" \
        --source=. \
        --push \
        --remote=origin
    REPO_URL="https://github.com/$GH_USER/$REPO_NAME"
fi

# 6. Set repo topics (SEO)
echo ""
echo "━━━ 5. Setting repo topics for SEO ━━━"
gh repo edit "$GH_USER/$REPO_NAME" \
    --add-topic bitcoin \
    --add-topic tax \
    --add-topic cryptocurrency \
    --add-topic fifo \
    --add-topic lifo \
    --add-topic hifo \
    --add-topic form-8949 \
    --add-topic tax-loss-harvesting \
    --add-topic open-source \
    --add-topic python \
    || echo "  (topics may have already been set)"

# 7. Done
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  ✓ DONE — repo public at:"
echo "    $REPO_URL"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "Next: drop the repo URL in your bios / tool footers for organic SEO."
