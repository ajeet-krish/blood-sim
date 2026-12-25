#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export PATH="$HOME/.blood/bin:$PATH"
blood build crucible.main -o ./build/crucible
blood test
python3 scripts/verify.py
