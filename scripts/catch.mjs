// Horolith - example catcher for the seconds faucet (Base mainnet).
//
// Usage (Node 18+):
//   npm install ethers
//   PRIVATE_KEY=0x... node scripts/catch.mjs
//
// SAFETY: use a DEDICATED wallet that holds only a few cents of ETH on Base.
// Never use your main wallet, never share the key, never commit it to git.
//
// The seconds faucet is an open race: in each block, the first call to
// catchSeconds() receives that block's seconds (at most 2 on Base). This script
// simulates the call first and only sends a transaction if it would catch something.

import { ethers } from "ethers";

const RPC = process.env.RPC_URL || "https://mainnet.base.org";
const HOROLITH = "0x03261fB0a46Bd41da7Ea33af52a94e7100f63eBc";
const ABI = ["function catchSeconds() returns (uint256 caught)"];

if (!process.env.PRIVATE_KEY) {
  console.error("Set PRIVATE_KEY (a dedicated wallet with a few cents of ETH on Base).");
  process.exit(1);
}

const provider = new ethers.JsonRpcProvider(RPC);
const wallet = new ethers.Wallet(process.env.PRIVATE_KEY, provider);
const horolith = new ethers.Contract(HOROLITH, ABI, wallet);

console.log("Catcher address:", wallet.address);

let busy = false;
provider.on("block", async (blockNumber) => {
  if (busy) return;
  busy = true;
  try {
    const caught = await horolith.catchSeconds.staticCall(); // simulation, costs nothing
    if (caught === 0n) return;
    const tx = await horolith.catchSeconds();
    const receipt = await tx.wait();
    console.log(`block ${blockNumber}: sent ${tx.hash} (status ${receipt.status})`);
  } catch (err) {
    console.error(`block ${blockNumber}:`, err.shortMessage || err.message);
  } finally {
    busy = false;
  }
});
