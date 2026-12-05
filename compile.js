const solc = require('solc'); const fs = require('fs'); const path = require('path');
const files = process.argv.slice(2);
const sources = {}; for (const f of files) sources[f] = { content: fs.readFileSync(f, 'utf8') };
function findImports(p) {
  for (const base of ['node_modules/', 'lib/forge-std/src/', '']) {
    let q = p.startsWith('forge-std/') ? 'lib/forge-std/src/' + p.slice(10) : (p.startsWith('@openzeppelin') ? 'lib/openzeppelin-contracts/contracts/' + p.slice('@openzeppelin/contracts/'.length) : p);
    if (fs.existsSync(q)) return { contents: fs.readFileSync(q, 'utf8') };
  }
  return { error: 'not found ' + p };
}
const input = { language: 'Solidity', sources, settings: { optimizer: { enabled: true, runs: 200 }, evmVersion: 'cancun', outputSelection: { '*': { '*': ['abi', 'evm.bytecode.object', 'evm.deployedBytecode.object'] } } } };
const out = JSON.parse(solc.compile(JSON.stringify(input), { import: findImports }));
let bad = false;
for (const e of out.errors || []) { console.log(e.formattedMessage); if (e.severity === 'error') bad = true; }
if (!bad) { fs.writeFileSync('build.json', JSON.stringify(out.contracts)); for (const [f, cs] of Object.entries(out.contracts)) for (const [n, c] of Object.entries(cs)) console.log(n, 'runtime bytes:', c.evm.deployedBytecode.object.length / 2); }
process.exit(bad ? 1 : 0);
