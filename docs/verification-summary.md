# Verification summary

Everything here can be re-run from a clone. Nothing touches Base mainnet for
writes, and nothing needs a funded key.

| Check | Command | Result |
| --- | --- | --- |
| Full settlement on a local Anvil chain | `./scripts/local_chain.sh && python run_demo.py` | poster funds 5 USDC, worker claims and submits, poster accepts, worker paid 4.975, fee 0.025, escrow back to 0. Committed output: [`demo-transcript.txt`](../demo-transcript.txt) |
| Settlement arithmetic and role split | `python -m unittest discover -s tests -v` | 24 tests, no network, no keys |
| Deployed contract quotes the same numbers | `./scripts/mainnet_readonly.sh` | `feeBps() = 50`, `quoteFee(5000000) = (25000, 4975000)`, `reviewWindow() = 259200`. Captured output: [`mainnet-readonly.txt`](mainnet-readonly.txt) |

## The four transactions from the committed run

Local Anvil, chain id 31337. The chain is deterministic, so a re-run reproduces
the same hashes from the same accounts.

| Step | Transaction |
| --- | --- |
| `postTask` (5 USDC funded) | `0x58326109f66c47d6c2168901b52e125c5ea3de8b3e48af557de6213204fe930b` |
| `claimTask` | `0x9bfe861238b41e46ea2cce7e771ef1c6a0d2dc1c999b24a5eb148ed637af6d7e` |
| `submitResult` | `0x56498a688df22d60af1ab44049dbf274a917279171ff6886bf6813859d382751` |
| `acceptTask` | `0x142ab6fa43987f308c68625c21d71aa74b5365d54564aea2abde19bebd1b7dcc` |

## Balances read back off the chain after acceptance

| Account | Base units | USDC |
| --- | --- | --- |
| poster | 9,995,000,000 | 9,995.000000 |
| worker | 4,975,000 | 4.975000 |
| fee recipient | 25,000 | 0.025000 |
| escrow | 0 | 0.000000 |

## What is deliberately not here

- No Base mainnet writes, and no mainnet deployment. The mainnet check above is
  `eth_call` only: no wallet, no signature, no transaction.
- No model API key. The demo drives the same AutoGen agents with a scripted
  client, so a reviewer can reproduce the settlement offline.
- No private keys. The only keys in the repository are Anvil's public test keys,
  which hold nothing and are published in the Foundry book.
