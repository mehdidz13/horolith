# Horolith — Proof of Time

> Every second is born once. If no one catches it, it is lost forever.

Contract for the **Base** network, Solidity 0.8.26. No admin, no pause, no hidden function: once deployed, nobody can change it.

## Contents

| File | Purpose |
| --- | --- |
| `src/Horolith.sol` | The core: seconds faucet, condensation, pioneers, tier faucets, maturation, line of seniority, Year forged off-calendar, creator's share, official pair |
| `src/HorolithUnit.sol` | The six tokens (hSEC, hMIN, hHOUR, hDAY, hMONTH, HORO): ERC-20 with no decimals, maturation, transfers to the core refused |
| `src/HorolithCalendar.sol` | The protocol calendar: 360 public days (12 months of 30 days) plus off-calendar days, in UTC |
| `test/test_horolith.py` | 27 tests on a local EVM |
| `remix/Horolith_remix.sol` | Single-file version for deploying with Remix (same code as `src/`) |
| `test/helpers/TestHelpers.sol` | **Test-only** contracts, never deployed |
| `lib/openzeppelin-contracts/` | The 5 OpenZeppelin 5.1.0 files used (MIT license) |

## The rules, as coded

1. **Seconds faucet**: in each block, the first call to `catchSeconds()` receives that block's seconds (at most 2 on Base). Older seconds will never be created, and the `SecondsLost` event keeps a trace of them. A lost attempt returns 0 without reverting: here it is an open race, the first transaction executed wins.
2. **Irreversible condensation** with `condense(tier, count, ingredients)`: 60 Seconds = 1 Minute, 60 Minutes = 1 Hour, 24 Hours = 1 Day, 30 Days = 1 Month, 12 Months = 1 Year (a Horolith).
3. **Pioneers**: a tier opens the first time it is created from the tier right below. After that, anyone can condense into it from any lower unit and mix units. The pioneer is recorded forever (`tierInfo`).
4. **Tier faucets, by seniority**: 1 Minute per hour, 1 Hour per day, 1 Day per month, 1 Month per year. In every 120-second window of a public day, 21 seconds are reserved for the active tiers (2 Minutes, 5 Hours, 4 Days, 10 Months): the total stays exactly one second per second. *Seconds are hunted, units are waited for*: during a release's window (the period after the one that produced it), mature holders call `participate(tier)`, whenever they want and in any order. When the window closes, the release goes to whoever has held the unit the longest; `settle(tier)` pays it (anyone can call it, and `participate` does it too). Winning restarts maturation: the winner goes back to the end of the line. A winner who no longer holds the unit when it is paid loses the release. No candidate: the release is lost.
5. **Maturation**: to take part at a tier faucet, an address must have held the unit for one period of that faucet (1 hour, 1 day, 30 days, 365 days). It starts when the address begins holding the unit and restarts after each win. **Receiving more units does not restart it**: nobody can block a rival by sending them a unit. Sending one's own balance to oneself does not restart it either. It never restricts transfers.
6. **Year**: no faucet. It can only be forged **during the off-calendar days**, and **only one Year in the whole world per civil year** (UTC). Each year's forger is recorded forever (`yearForger`).
7. **The founder's second and the calendar**: the last second of every minute (UTC) belongs to the creator, **forever**: 1 second in 60. It never belongs to the seconds faucet and nobody needs to catch it: it accrues on its own, and `payCreator()` mints everything due to the creator, as hSEC (anyone can call it, only the creator receives, the amount can never change). Seconds 1 to 59 of each minute are for everyone. The calendar has 360 public days (12 months of 30 days), then 5 off-calendar days (6 in leap years), the only days when the Year can be forged; apart from the founder's second, they belong entirely to the seconds faucet.
8. **Official pair**: the hSEC/WETH pair is created empty on Uniswap v2 at deployment and its address is recorded (`officialPair`). The contract adds no liquidity. Nothing can stop other markets from existing: this is simply the one the contract recognizes.

Every rule is also explained in the code comments.

## Running the tests

Requires Node.js and Python 3.

```bash
npm install
pip install "eth-tester[py-evm]" web3
node compile.js src/Horolith.sol test/helpers/TestHelpers.sol
python test/test_horolith.py
```

Expected: `27/27 tests reussis`.

With Foundry, `forge build` compiles the project as is. For a first automated security scan: `slither .`

## What to know, plainly

- **The seconds faucet is a race; the tier faucets are not.** Seconds will mostly go to bots: they are the ore. For units, speed is useless: only seniority counts.
- **A mature address is not a person.** Someone who spreads 10 Minutes over 10 addresses gets 10 places in line. Each place locks a real unit: it amounts to playing pro rata to what one holds, in order of seniority.
- **One second in 60 belongs to the creator, forever**: the last of each minute, about 1.67% of all the time created, whether or not anyone catches it. It is the only reserved share; there is no admin, and the rule is written in the code. The creator is also a holder like any other in the lines.
- **Emission depends on activity**: a second only exists if someone catches it in its block.
- **No promise of value.** The creator only provides symbolic liquidity (about one euro) on the official pair. Any further liquidity comes from participants who believe in the project. No price is guaranteed, supported or defended, and the creator sells nothing.

## Deploying

The constructor takes three parameters: the **creator** address (receives the founder's second), the **Uniswap v2 factory** and **WETH**.

**1. First on the Base Sepolia testnet** (free), without a pair (`0x0`):

```bash
forge create src/Horolith.sol:Horolith --rpc-url https://sepolia.base.org --account <your-foundry-account> --broadcast --constructor-args <creator_address> 0x0000000000000000000000000000000000000000 0x4200000000000000000000000000000000000006
```

**2. Then on Base**, with the official pair:

| Parameter | Address on Base |
| --- | --- |
| Uniswap v2 factory | `0x8909Dc15e40173Ff4699343b6eB8132c65e18eC6` |
| WETH | `0x4200000000000000000000000000000000000006` |

```bash
forge create src/Horolith.sol:Horolith --rpc-url https://mainnet.base.org --account <your-foundry-account> --broadcast --verify --constructor-args <creator_address> 0x8909Dc15e40173Ff4699343b6eB8132c65e18eC6 0x4200000000000000000000000000000000000006
```

Use an encrypted Foundry account (`cast wallet import`): never paste a private key in plain text, and never share it.

After deployment, the six token addresses are returned by `unit(0)` to `unit(5)`.

The creator address is recorded forever: use a hardware wallet or a Safe, never an address whose keys could be lost.

*A second gone never returns. Here, it leaves a trace.*

## Live deployment (Base mainnet)

Deployed on 5 December 2026 to Base (chain ID 8453), using Remix and MetaMask:

- Horolith contract: `0x03261fB0a46Bd41da7Ea33af52a94e7100f63eBc`
- Deployment transaction: `0xf575ab3a7408adbb27f3c78df200edcabf16046e1b34a08a1e5b6531d58196be` (block 66423524)
- Creator: `0x4Bf25Af80437B2a8c2175B876489d3d9FCE9A802` (recorded forever)
- Constructor: Uniswap v2 factory = `0x8909Dc15e40173Ff4699343b6eB8132c65e18eC6`, WETH = `0x4200000000000000000000000000000000000006`
- Official hSEC/WETH pair (created empty, no liquidity): `0xaEc11BC552e4786b97973027c150e04BCDC66886`
- Build: solc 0.8.26, EVM cancun, optimizer 200; single file `remix/Horolith_remix.sol`
- Source verified (exact match) on Sourcify and Blockscout
- Details and the six token addresses: `Deploiement-Base.md`

The addresses above are the only official ones. Any other address using the same name is not linked to this project.

## Rehearsal (Base Sepolia, previous rule)

A rehearsal ran on the Base Sepolia testnet (chain ID 84532), contract `0x5f05a795B85F89597342D784D9b93Dd410F9b242`. It carried the previous creator rule, since replaced; it has no value. Details: `Deploiement-Sepolia.md`.

## Still to do

- [ ] Run `slither .`
- [ ] Optionally add the symbolic liquidity (about one euro) to the official pair.

*A second gone never returns. Here, it leaves a trace.*
