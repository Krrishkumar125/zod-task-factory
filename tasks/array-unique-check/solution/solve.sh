#!/bin/bash
# Reference solution: applies the patch in this folder to the repository at the base commit.
set -euo pipefail
cd /app
git apply --whitespace=nowarn /solution/solution.patch
echo "reference patch applied"
