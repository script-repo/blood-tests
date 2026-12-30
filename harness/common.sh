#!/usr/bin/env bash
set -euo pipefail

export PATH="$HOME/.local/bin:$HOME/.local/opt/blood-llvm/bin:$HOME/.cargo/bin:$HOME/.local/opt/go/bin:$PATH"
export BLOOD_BROWSER_NO_UPDATE_NOTIFIER=1
export LC_ALL=C

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export REPO_ROOT
