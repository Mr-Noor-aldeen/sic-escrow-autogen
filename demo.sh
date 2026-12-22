#!/usr/bin/env bash
# One command from a clean clone: local Anvil, SIC's own contracts, two AutoGen
# agents, and a real settlement. Free: nothing here touches a real chain, a real
# key or real money.
#
#   bash demo.sh
#
# It needs Foundry (anvil, cast, forge), Node 20+ and Python 3.10+, and network
# access on the first run for the SIC clone, the npm package and pip.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

SIC_REPO="https://github.com/siccfo/sic-escrow.git"
SIC_COMMIT="834b12def092c0008672f57defca35391e0a1e04"
SIC_SRC="${SIC_SRC:-$ROOT/../sic-src}"
PORT="${PORT:-18545}"

# Writes are off unless this is exactly "true". The demo is the place that turns
# them on, against the local chain this script starts.
export SIC_ALLOW_WRITES=true

# Published Anvil test keys: account #3 and #4 of the standard anvil mnemonic.
# They hold nothing, they are in the Foundry book, and they exist only for the
# local chain this script starts. Anywhere else, set these yourself.
export SIC_POSTER_KEY=0x7c852118294e51e653712a81e05800f419141751be58f605c371e15141b007a6
export SIC_WORKER_KEY=0x47e179ec197488593b187f80a00eb0da91f1b9d0b13f8733639f19c30a34926a
export npm_config_update_notifier=false
export PATH="$HOME/.foundry/bin:$PATH"

say() { printf '\n== %s\n' "$*"; }
die() { printf '%s\n' "$*" >&2; exit 1; }

say "checking prerequisites"
command -v git >/dev/null || die "git is required"
command -v node >/dev/null || die "Node 20+ is required (npx runs sic-escrow-mcp)"
node -e 'process.exit(Number(process.versions.node.split(".")[0]) >= 20 ? 0 : 1)' \
  || die "Node 20+ is required, found $(node --version)"
command -v python3 >/dev/null || die "Python 3.10+ is required"
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' \
  || die "Python 3.10+ is required, found $(python3 --version)"
for tool in anvil cast forge; do
  command -v "$tool" >/dev/null \
    || die "$tool not found. Install Foundry first: curl -L https://foundry.paradigm.xyz | bash && foundryup"
done
printf 'ok: node %s, %s, forge %s\n' "$(node --version)" "$(python3 --version)" "$(forge --version | head -1 | awk '{print $3}')"

say "SIC source at $SIC_COMMIT"
if [ ! -d "$SIC_SRC/.git" ]; then
  git clone -q --single-branch --branch main "$SIC_REPO" "$SIC_SRC"
fi
git -C "$SIC_SRC" fetch -q --depth 1 origin "$SIC_COMMIT" 2>/dev/null || true
git -C "$SIC_SRC" checkout -q "$SIC_COMMIT"
[ "$(git -C "$SIC_SRC" rev-parse HEAD)" = "$SIC_COMMIT" ] \
  || die "$SIC_SRC is not at $SIC_COMMIT"
printf 'ok: %s at %s\n' "$SIC_SRC" "$(git -C "$SIC_SRC" rev-parse --short HEAD)"

say "building SIC contracts (make deps, forge build)"
if ! (cd "$SIC_SRC" && make deps && forge build) > /tmp/sic-demo-build.log 2>&1; then
  tail -25 /tmp/sic-demo-build.log >&2
  die "building the SIC contracts failed"
fi
printf 'ok: contracts compiled (log in /tmp/sic-demo-build.log)\n'

say "python dependencies"
[ -d .venv ] || python3 -m venv .venv
if ! .venv/bin/pip install -q -r requirements.txt > /tmp/sic-demo-pip.log 2>&1; then
  tail -25 /tmp/sic-demo-pip.log >&2
  die "installing the Python dependencies failed"
fi
printf 'ok: .venv ready\n'

say "fresh local chain on 127.0.0.1:$PORT"
pkill -f "anvil --host 127.0.0.1 --port $PORT" 2>/dev/null || true
rm -f .env.local
trap 'pkill -f "anvil --host 127.0.0.1 --port '"$PORT"'" 2>/dev/null || true' EXIT
bash scripts/local_chain.sh

say "two AutoGen agents settle a task"
.venv/bin/python run_demo.py

say "demo finished"
printf 'The Anvil this script started has been stopped. .env.local holds the addresses of this run.\n'
