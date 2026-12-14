#!/bin/sh
# Fetch daily commodity prices, then commit and push data.json when it changes.
set -eu

python --version
git --version
python -m pip install --no-cache-dir yfinance resend pytz pandas
python main.py

git config --local user.name "buildkite[bot]"
git config --local user.email "buildkite[bot]@users.noreply.github.com"
git add -- data.json

if git diff --cached --quiet -- data.json; then
  echo "No changes to commit"
else
  git commit -m "Update daily prices"
  git config --local credential.helper ""
  git config --local --add credential.helper '!f() { printf "username=x-access-token\npassword=%s\n" "$GITHUB_TOKEN"; }; f'
  git config --local url."https://github.com/".insteadOf "git@github.com:"
  git config --local --add url."https://github.com/".insteadOf "ssh://git@github.com/"
  git push origin "HEAD:$BUILDKITE_BRANCH"
fi
