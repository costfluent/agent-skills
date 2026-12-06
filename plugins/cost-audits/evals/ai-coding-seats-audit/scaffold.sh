#!/usr/bin/env bash
# Puts the case's per-member export and member-to-team map in the run's working directory.
set -euo pipefail
cp "$(dirname "$0")/../fixtures/cursor-members.csv" ./cursor-members.csv
cp "$(dirname "$0")/../fixtures/teams.csv" ./teams.csv
