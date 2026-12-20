#!/usr/bin/env bash
# Start a local Anvil, deploy MockUSDC + SICEscrow, and write .env.local.
# Free: nothing here touches a real chain or real money.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SIC_SRC="${SIC_SRC:-$ROOT/../sic-src}"
PORT="${PORT:-18545}"
RPC="http://127.0.0.1:${PORT}"
DEPLOYER_KEY="0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80" # anvil #0, public

[[ -d "$SIC_SRC" ]] || { echo "Set SIC_SRC to a clone of github.com/siccfo/sic-escrow" >&2; exit 1; }
export PATH="$HOME/.foundry/bin:$PATH"

if ! cast chain-id --rpc-url "$RPC" >/dev/null 2>&1; then
  echo "Starting Anvil on $RPC"
  nohup anvil --host 127.0.0.1 --port "$PORT" --chain-id 31337 --silent > /tmp/sic-adk-anvil.log 2>&1 &
  for _ in $(seq 1 100); do cast chain-id --rpc-url "$RPC" >/dev/null 2>&1 && break; sleep 0.1; done
fi

cd "$SIC_SRC"
PRIVATE_KEY="$DEPLOYER_KEY" forge script script/DeployLocal.s.sol:DeployLocal \
  --rpc-url "$RPC" --broadcast --non-interactive > /tmp/sic-adk-deploy.log 2>&1

USDC=$(grep -oE 'MockUSDC +0x[0-9a-fA-F]{40}' /tmp/sic-adk-deploy.log | tail -1 | awk '{print $2}')
ESCROW=$(grep -oE 'SICEscrow +0x[0-9a-fA-F]{40}' /tmp/sic-adk-deploy.log | tail -1 | awk '{print $2}')
[[ -n "$USDC" && -n "$ESCROW" ]] || { echo "Deploy failed, see /tmp/sic-adk-deploy.log" >&2; exit 1; }

cat > "$ROOT/.env.local" <<ENV
SIC_RPC_URL=$RPC
SIC_ESCROW_ADDRESS=$ESCROW
SIC_USDC_ADDRESS=$USDC
SIC_MAINNET=false
SIC_ADK_ALLOW_WRITES=true
SIC_MCP_MAX_TASK_USDC=5
SIC_POSTER_ADDRESS=0x90F79bf6EB2c4f870365E785982E1f101E93b906
SIC_WORKER_ADDRESS=0x15d34AAf54267DB7D7c367839AAf71A00a2C6A65
ENV

echo "escrow $ESCROW"
echo "usdc   $USDC"
echo "wrote $ROOT/.env.local"
