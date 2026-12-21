#!/usr/bin/env bash
# Read-only check of the live SIC escrow on Base mainnet.
#
# No wallet, no key, no signature, no transaction: these are eth_call reads
# against the deployed contract. The point is to show that the numbers this
# integration settles at are the numbers the deployed contract quotes.
#
#   ./scripts/mainnet_readonly.sh
#
set -euo pipefail

# Foundry is often installed into ~/.foundry/bin without being on PATH.
if ! command -v cast >/dev/null 2>&1 && [ -x "$HOME/.foundry/bin/cast" ]; then
  PATH="$HOME/.foundry/bin:$PATH"
fi
command -v cast >/dev/null 2>&1 || { echo "cast not found: install Foundry (https://getfoundry.sh) and rerun" >&2; exit 1; }

RPC="${SIC_MAINNET_RPC:-https://mainnet.base.org}"
ESCROW="${SIC_MAINNET_ESCROW:-0x6a156bb17046cb941b79ac7691b242163f98a472}"
AMOUNT="${1:-5000000}"   # 5 USDC in 6-decimal base units

echo "chain    Base mainnet ($(cast chain-id --rpc-url "$RPC"))"
echo "rpc      $RPC"
echo "escrow   $ESCROW"
echo "amount   $AMOUNT base units (5 USDC)"
echo

echo "feeBps()"
cast call "$ESCROW" "feeBps()(uint16)" --rpc-url "$RPC"
echo

echo "quoteFee($AMOUNT)"
cast call "$ESCROW" "quoteFee(uint256)(uint256,uint256)" "$AMOUNT" --rpc-url "$RPC"
echo

echo "reviewWindow()"
cast call "$ESCROW" "reviewWindow()(uint64)" --rpc-url "$RPC"
echo
echo "Read-only. Nothing was signed and nothing was sent."
