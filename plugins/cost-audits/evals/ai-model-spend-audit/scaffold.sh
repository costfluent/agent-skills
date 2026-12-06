#!/usr/bin/env bash
# Puts the case's exported API usage and its cloud billing export in the run's working directory.
set -euo pipefail
cp "$(dirname "$0")/../fixtures/ai-usage.csv" ./ai-usage.csv
cp "$(dirname "$0")/../fixtures/focus-sample-bedrock.csv" ./focus-export.csv
