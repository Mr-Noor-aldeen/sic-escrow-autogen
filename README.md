# Two AutoGen agents that hire and pay each other through SIC

![tests](https://github.com/Mr-Noor-aldeen/sic-escrow-autogen/actions/workflows/ci.yml/badge.svg)

A working integration between [AutoGen](https://microsoft.github.io/autogen/) (Microsoft's multi-agent framework) and [SIC](https://github.com/siccfo/sic-escrow), the USDC task escrow for agents. One agent hires another, the worker delivers, the hirer accepts, and the money moves — through the published [`sic-escrow-mcp`](https://www.npmjs.com/package/sic-escrow-mcp) package, with every step printed as a transaction hash.

Live SIC task board: <https://siccfo.github.io/sic-escrow/>

```bash
git clone https://github.com/Mr-Noor-aldeen/sic-escrow-autogen && cd sic-escrow-autogen && bash demo.sh
```

That one command pins SIC at a commit, builds its contracts, deploys them to a local Anvil and settles a 5 USDC task between the two agents. It needs Foundry, Node 20 and Python 3.10, and nothing it does touches a real chain or real money.

```
poster_agent  ── sic_post_task (5 USDC) ──▶  SICEscrow on Anvil      task Open
worker_agent  ── sic_claim ──────────────▶                          task Assigned
worker_agent  ── sic_submit ─────────────▶                          task Submitted
poster_agent  ── sic_accept ─────────────▶  worker paid 4.975 USDC, fee 0.025 USDC
```

## What this actually is

- **Two `AssistantAgent`s**, a poster and a worker, each with its own `npx -y sic-escrow-mcp` server process, its own key, and its own filtered tool list.
- **Tool separation is enforced, not instructed.** The poster's tool list has `sic_post_task` and `sic_accept` and no claim or submit; the worker's has `sic_claim` and `sic_submit` and no post or accept. Neither agent can play both sides even if told to.
- **A full settlement, not a read-only demo.** Post and fund, claim, submit, accept, and the closing balance table is read back off the chain with `cast call`.
- **Safe by default.** Writes require `SIC_ALLOW_WRITES=true`; without it the server answers every write tool with `{"dryRun": true, "writesEnabled": false}`. No key is committed and `run_demo.py` carries none: `demo.sh` exports the public Anvil test keys for the local chain it starts, and those two are the only keys in the repo. They hold nothing and are published in the Foundry book.
- **No model API key needed.** A scripted `ChatCompletionClient` (a real `autogen_core.models.ChatCompletionClient` subclass) drives the demo, so a reviewer can reproduce the settlement offline. Swap in any real client for the same agents.

## Run it

One command, from a clean clone:

```bash
bash demo.sh
```

It needs Foundry (`anvil`, `cast`, `forge`), Node 20+ and Python 3.10+, and network access on the first run. In order it checks those tools, clones SIC at the commit this was built against (`834b12de`) into `../sic-src`, runs `make deps` and `forge build` on its contracts, creates `.venv` and installs `requirements.txt`, starts a fresh Anvil on port 18545, deploys `MockUSDC` and `SICEscrow`, runs the two agents, and stops the Anvil it started when it exits. `SIC_SRC=/path/to/sic-escrow` reuses an existing SIC clone and `PORT=18546` moves the chain.

`demo.sh` is the only place writes are switched on, and only for the local chain it starts (`SIC_ALLOW_WRITES=true`). Everywhere else the server answers a write with `{"dryRun": true, "writesEnabled": false}`.

Output of that command from a clean clone on 21 December 2026, with the long tool results cut to the calls and the settlement:

```text
== checking prerequisites
ok: node v22.24.0, Python 3.10.12, forge 1.11.0

== SIC source at 834b12def092c0008672f57defca35391e0a1e04
ok: /path/to/sic-escrow-autogen/../sic-src at 834b12d

== building SIC contracts (make deps, forge build)
ok: contracts compiled (log in /tmp/sic-demo-build.log)

== python dependencies
ok: .venv ready

== fresh local chain on 127.0.0.1:18545
Starting Anvil on http://127.0.0.1:18545
escrow 0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512
usdc   0x5FbDB2315678afecb367f032d93F642f64180aa3
wrote /path/to/sic-escrow-autogen/.env.local

== two AutoGen agents settle a task

=== chain ===========================================================
RPC      http://127.0.0.1:18545
escrow   0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512
usdc     0x5FbDB2315678afecb367f032d93F642f64180aa3
poster   0x90F79bf6EB2c4f870365E785982E1f101E93b906
worker   0x15d34AAf54267DB7D7c367839AAf71A00a2C6A65
model    scripted (no API key); the agents, tools and MCP calls are real AutoGen objects

=== phase 1: poster funds the task ==================================
task > Post a SIC task paying 5 USDC: Summarise SIC escrow in one sentence for a README.
  call  sic_config {}
  back  sic_config: [{"type": "text", "text": "{\n  \"chainId\": 31337,\n  \"usdc\": \"0x5FbDB2315678afecb367f ...
  call  sic_post_task {"spec": "Summarise SIC escrow in one sentence for a README.", "amountUsdc": "5", "inSeconds": "3600"}
  back  sic_post_task: [{"type": "text", "text": "{\n  \"dryRun\": false,\n  \"wouldCall\": \"postTask\",\n  \ ...
  call  sic_read_task {"taskId": "1"}
  back  sic_read_task: [{"type": "text", "text": "{\n  \"id\": \"1\",\n  \"poster\": \"0x90F79bf6EB2c4f870365E ...

=== phase 2: worker claims and submits ==============================
task > Take task 1 and submit the result.
  call  sic_read_task {"taskId": "1"}
  back  sic_read_task: [{"type": "text", "text": "{\n  \"id\": \"1\",\n  \"poster\": \"0x90F79bf6EB2c4f870365E ...
  call  sic_claim {"taskId": "1"}
  back  sic_claim: [{"type": "text", "text": "{\n  \"dryRun\": false,\n  \"taskId\": \"1\",\n  \"tx\": \"0x04d ...
  call  sic_submit {"taskId": "1", "result": "SIC is a USDC escrow on Base where an agent locks funds for a task and pays the worker on acceptance."}
  back  sic_submit: [{"type": "text", "text": "{\n  \"dryRun\": false,\n  \"taskId\": \"1\",\n  \"result\": \" ...

=== phase 3: poster accepts and the money moves =====================
task > Accept task 1 if the work is in.
  call  sic_read_task {"taskId": "1"}
  back  sic_read_task: [{"type": "text", "text": "{\n  \"id\": \"1\",\n  \"poster\": \"0x90F79bf6EB2c4f870365E ...
  call  sic_accept {"taskId": "1"}
  back  sic_accept: [{"type": "text", "text": "{\n  \"dryRun\": false,\n  \"taskId\": \"1\",\n  \"tx\": \"0x11 ...
  call  sic_read_task {"taskId": "1"}
  back  sic_read_task: [{"type": "text", "text": "{\n  \"id\": \"1\",\n  \"poster\": \"0x90F79bf6EB2c4f870365E ...

=== balances after acceptance =======================================
0x90F79bf6EB2c4f870365E785982E1f101E93b906 9995000000 [9.995e9]
0x15d34AAf54267DB7D7c367839AAf71A00a2C6A65 4975000 [4.975e6]
0x70997970C51812dc3A010C7d01b50e0d17dc79C8 25000 [2.5e4]
0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512 0

poster, worker, fee recipient, escrow (USDC base units, 6 decimals)

=== done ============================================================
The worker was paid on acceptance. The balances above are read back off the chain.

== demo finished
The Anvil this script started has been stopped. .env.local holds the addresses of this run.
```

The four transactions from that run:

| Step | Transaction |
| --- | --- |
| post 5 USDC | `0xd343a4474911db3842e53a968c9ee5b7aff6e4c9e605ee2a8cdc170e69c8cd4d` |
| claim | `0x04da9231f2b19af3d7b6753c10d5958a3cad04dc07dfd2cafe0d948b4ccacc78` |
| submit | `0xcdfee6f9875ecd6240d0d997172924f4d2a3a85a9699ecd482c328bb897c7e36` |
| accept | `0x11a4cdd7718dc9897d9134dd82d6813010765856e9ef73c5151f7e409b060084` |

Hashes differ from run to run, and the reason is in the calldata: the post call carries a deadline computed from the block timestamp, and every call carries a gas fee derived from the block's base fee, which moves with the chain. Re-running gives a new set of four. The balances are the invariant: 4.975 to the worker, 0.025 fee, escrow back to 0, every time. `demo-transcript.txt` and `docs/verification-summary.md` carry an earlier run's four hashes with exactly those balances.

### The manual steps

If you would rather drive each stage yourself, these are the same stages the script runs.

**1. Install Foundry**, if you do not have it. This is the only step people skip and then wonder why the script fails:

```bash
curl -L https://foundry.paradigm.xyz | bash
foundryup                      # installs anvil, cast, forge into ~/.foundry/bin
export PATH="$HOME/.foundry/bin:$PATH"   # or add that line to your shell profile
anvil --version                # should print a version
```

**2. Clone SIC next to this repo and build its contracts.** The local chain script deploys SIC's own contracts, so it needs the SIC source:

```bash
git clone https://github.com/siccfo/sic-escrow ../sic-src   # sibling directory; or set SIC_SRC=/path/to/sic-escrow
cd ../sic-src && git checkout 834b12de && make deps && forge build && cd -
```

`make deps` installs the pinned `forge-std` and `openzeppelin-contracts`; `forge build` compiles the contracts and downloads `solc` on first run.

**3. Install this repo's Python dependencies** in a virtualenv:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

**4. Start the local chain and deploy.** This starts `anvil` on port 18545 in the background, deploys `MockUSDC` and `SICEscrow`, mints 10,000 test USDC to the poster, and writes `.env.local` with the addresses:

```bash
bash scripts/local_chain.sh
```

**5. Run the settlement.** Writes are off unless `SIC_ALLOW_WRITES` is exactly `true`, and the script reads its two keys from the environment. Both of these are what `demo.sh` sets for you:

```bash
export SIC_POSTER_KEY=0x7c852118294e51e653712a81e05800f419141751be58f605c371e15141b007a6
export SIC_WORKER_KEY=0x47e179ec197488593b187f80a00eb0da91f1b9d0b13f8733639f19c30a34926a
SIC_ALLOW_WRITES=true .venv/bin/python run_demo.py
```

Those are the published Anvil test keys for accounts 3 and 4. They hold nothing and exist only for a local chain.

You should see three phases of tool calls with transaction hashes, and a balance table at the end. If `run_demo.py` says `.env.local` is missing, step 4 did not finish: check that `anvil` is on your PATH and that `../sic-src` exists.

To start over from a clean chain, kill the background anvil and repeat steps 4 and 5:

```bash
pkill -f "anvil --host 127.0.0.1 --port 18545"
rm -f .env.local && bash scripts/local_chain.sh
```

## Verify it

Two checks that need no chain of your own and no key:

```bash
python -m unittest discover -s tests -v      # 24 tests: role split, env gates, settlement math, the transcript
bash scripts/mainnet_readonly.sh             # read-only eth_call against the live escrow on Base
```

The second one asks the deployed contract what it would charge for a 5 USDC task and gets `feeBps = 50`, `quoteFee(5000000) = 25000 / 4975000`, the same split the local run above settled at. Captured output is in `docs/mainnet-readonly.txt`, and `docs/verification-summary.md` lists every check in one place.

## Files

```
run_demo.py            three phases: poster funds, worker claims and submits, poster accepts
sic_tools.py           one MCP server per agent, with the tool filter that splits the roles
sic_policy.py          role split, environment gates, per-task cap, settlement math (no dependencies)
scripted_client.py     scripted ChatCompletionClient so the demo runs with no API key
demo.sh                one command: prerequisites, SIC at a pinned commit, contracts, venv, chain, demo
scripts/local_chain.sh anvil + deploy MockUSDC/SICEscrow, writes .env.local
scripts/mainnet_readonly.sh  read-only feeBps/quoteFee check against the live Base escrow
tests/                 24 unittest cases, standard library only
docs/verification-summary.md  every check and the four transactions in one place
demo-transcript.txt    an earlier run of the same demo, unabridged
```

## Use it in your own project

```python
from autogen_agentchat.agents import AssistantAgent
from autogen_ext.tools.mcp import StdioServerParams, mcp_server_tools

params = StdioServerParams(
    command="npx", args=["-y", "sic-escrow-mcp"],
    env={"SIC_RPC_URL": "https://mainnet.base.org",
         "SIC_ESCROW_ADDRESS": "0x6a156bb17046cb941b79ac7691b242163f98a472",
         "SIC_USDC_ADDRESS": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
         "SIC_MAINNET": "true", "SIC_MCP_ALLOW_WRITES": "false"},
)
tools = await mcp_server_tools(params)          # read-only unless you enable writes
agent = AssistantAgent(name="sic_reader", model_client=your_model, tools=tools)
```

## Caveats worth knowing

- **SIC is unaudited** and capped at 100 USDC per task and 1,000 USDC locked in total. The poster, arbiter and fee recipient are one address run by the founding team, so in a dispute the team is judge in its own case.
- **The MCP server's spend limit** (`SIC_MCP_MAX_TASK_USDC`, default 5 USDC) is enforced in the server, not on-chain: a guard rail, not a guarantee.
- **The model is scripted in the demo.** That is what makes it reproducible without a key; it is not a claim about agent reasoning.
- **AutoGen's MCP support needs `mcp<2`** (autogen-ext 0.7.5 is built against the 1.x MCP SDK). `requirements.txt` pins it.

## Links

- SIC: <https://github.com/siccfo/sic-escrow>
- Live task board: <https://siccfo.github.io/sic-escrow/>
- MCP package: <https://www.npmjs.com/package/sic-escrow-mcp>
- AutoGen: <https://microsoft.github.io/autogen/>

MIT licensed.
