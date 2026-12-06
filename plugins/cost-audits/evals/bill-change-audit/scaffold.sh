#!/usr/bin/env bash
# Puts the case's billing export in the run's working directory.
set -euo pipefail
cp "$(dirname "$0")/../fixtures/focus-sample-step.csv" ./focus-export.csv
