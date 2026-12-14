#!/usr/bin/env bash
set -euo pipefail

[[ $GITHUB_REPOSITORY == yasha1971-coder/hw-apex-bench && $GITHUB_REF == refs/heads/main ]]
[[ $GITHUB_RUN_ID =~ ^[1-9][0-9]*$ ]]
summary=$(realpath "$1")
branch="robot/nightly-$GITHUB_RUN_ID"
run_url="$GITHUB_SERVER_URL/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID"
if [[ -n $(gh pr list --repo "$GITHUB_REPOSITORY" --head "$branch" --state merged --json number --jq '.[0].number // empty') ]]; then
  exit 0
fi

git fetch --no-tags --depth=1 origin main
git switch --detach FETCH_HEAD
started=$(gh api "repos/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID" --jq '.run_started_at')
date=${started%%T*}
[[ $date =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]
python3 benchmarks/compressed-access/nightly.py prepare . "$summary" "$started" "$GITHUB_SHA" "$GITHUB_RUN_ID"
git add -- docs/RESULTS/LATEST.md "docs/RESULTS/history/$date.md"
[[ $(git diff --cached --name-only) ]] || exit 0

git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
gh auth setup-git --hostname github.com
git commit -m "ROBOT: accepted compressed-access results for $date"
remote=$(git ls-remote --heads origin "refs/heads/$branch")
if [[ -n $remote ]]; then
  # A retry may reuse the same proposal after an interrupted create or merge request.
  git fetch --no-tags --depth=1 origin "refs/heads/$branch"
  git diff --exit-code FETCH_HEAD HEAD -- docs/RESULTS/LATEST.md "docs/RESULTS/history/$date.md"
else
  git push origin "HEAD:refs/heads/$branch"
fi
number=$(gh pr list --repo "$GITHUB_REPOSITORY" --head "$branch" --state open --json number --jq '.[0].number // empty')
if [[ -z $number ]]; then
  url=$(gh pr create --repo "$GITHUB_REPOSITORY" --base main --head "$branch" \
    --title "ROBOT: accepted compressed-access results for $date" --body "Benchmark and receipts: $run_url")
  number=${url##*/}
fi
gh pr merge "$number" --repo "$GITHUB_REPOSITORY" --auto --squash
