# Horolith — Proof of Time

*English first. [Version française plus bas](#horolith--proof-of-time-version-française).*

**Play in your browser: [mehdidz13.github.io/horolith](https://mehdidz13.github.io/horolith/)** (live counter of lost seconds, one-click catch with MetaMask).

> Every second is born once. If no one catches it, it is lost forever.

Contract for the **Base** network, Solidity 0.8.26. No admin, no pause, no hidden function: once deployed, nobody can change it.

## Contents

| File | Purpose |
| --- | --- |
| `src/Horolith.sol` | The core: seconds faucet, condensation, pioneers, tier faucets, maturation, line of seniority, Year forged off-calendar, creator's share, official pair |
| `src/HorolithUnit.sol` | The six tokens (hSEC, hMIN, hHOUR, hDAY, hMONTH, HORO): ERC-20 with no decimals, maturation, transfers to the core refused |
| `src/HorolithCalendar.sol` | The protocol calendar: 360 public days (12 months of 30 days) plus off-calendar days, in UTC |
| `test/test_horolith.py` | 27 tests on a local EVM |
| `scripts/catch.mjs` | Example script to catch seconds automatically (dedicated wallet only) |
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

## Official channels

- Code and documentation: this repository.
- Announcements: Telegram channel [t.me/Horolith](https://t.me/Horolith) (announcements only, nobody can post but the creator).
- X (Twitter): [x.com/Horolith](https://x.com/Horolith) (announcements; the only official account).
- Be careful with copies: any channel, account or token that is not linked from this README is not official. The creator will never ask for your seed phrase or private key.

## Founder's commitments

The contract gives the creator one second in sixty, forever. It cannot stop him from selling them, so he makes these commitments in public. They are personal promises, not enforced by code, and anyone can check them on-chain at the creator address `0x4Bf25Af80437B2a8c2175B876489d3d9FCE9A802`.

- **Reinvest:** part of the founder's seconds goes back into the official pair as liquidity, together with ETH, on a regular basis.
- **Sell slowly:** the creator never sells more than 10% of his hSEC balance in any 7-day period.
- **Report:** every liquidity addition and every sale is announced on [x.com/Horolith](https://x.com/Horolith).

This is not a promise of value. It only limits what the creator himself does.

## How to catch your first second

The easiest way is the page [mehdidz13.github.io/horolith](https://mehdidz13.github.io/horolith/): connect MetaMask on Base and press "Catch a second". You need a wallet (MetaMask) on the **Base** network with a few cents of ETH. To call the contract directly instead:

1. Open [Remix](https://remix.ethereum.org), connect MetaMask on Base, and load the contract at `0x03261fB0a46Bd41da7Ea33af52a94e7100f63eBc` (use the single file `remix/Horolith_remix.sol` and "At Address").
2. Call `catchSeconds()` and confirm in your wallet. If you were first in the block, you receive that block's seconds (at most 2); otherwise the call returns 0.
3. Add the hSEC token to your wallet to see your balance: `0xbAdeF1454AC82889610d629993FAD20DDddd315a` (0 decimals).
4. To play the race automatically, see [`scripts/catch.mjs`](scripts/catch.mjs). Use a dedicated wallet with a few cents of ETH, never your main one.

**Links.** [Contract on Blockscout](https://base.blockscout.com/address/0x03261fB0a46Bd41da7Ea33af52a94e7100f63eBc) · [hSEC token](https://base.blockscout.com/token/0xbAdeF1454AC82889610d629993FAD20DDddd315a) · [Official Uniswap v2 pair](https://base.blockscout.com/address/0xaEc11BC552e4786b97973027c150e04BCDC66886) · [DexScreener](https://dexscreener.com/base/0xaEc11BC552e4786b97973027c150e04BCDC66886)

**MetaMask may show a "high risk address" warning on hSEC.** The token is brand new and flagged by Blockaid, the security service MetaMask uses; a review has been requested. Its source is verified on [Basescan](https://basescan.org/address/0xbAdeF1454AC82889610d629993FAD20DDddd315a#code). Check that the address is exactly `0xbAdeF1454AC82889610d629993FAD20DDddd315a`: the official addresses are the ones in this README only.

**Read this first.** This is a game token with no promise of value. The creator provides only symbolic liquidity (about 3 cents) and sells nothing. Most new tokens go to zero. Only risk what you can accept to lose. This is not financial advice.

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
- Source verified for all seven contracts (core and the six tokens): exact match on Sourcify, verified on Basescan; the core is also verified on Blockscout
- Details and the six token addresses: `Deploiement-Base.md`

The addresses above are the only official ones. Any other address using the same name is not linked to this project.

### Symbolic liquidity (5 December 2026)

The official pair holds **26 hSEC + 0.000025 ETH** (about 3 cents), added by the creator through the Uniswap interface, with a starting price close to the cost of catching a second. No price is guaranteed, supported or defended; anyone who believes in the project can add liquidity. Details: `Deploiement-Base.md`.

### Liquidity added and LP burned (7 December 2026)

- The creator claimed his founder's seconds (`payCreator`, 3,428 hSEC) and added **1,000 hSEC + 0.00136 ETH** to the official pair: tx `0x38fe5ae158f967fb1f456d88f0638ed0ed94ed60397c6b4acadaea2bda41bd7c`. The pool then held 1,022 hSEC.
- **All the creator's LP tokens were burned** (sent to `0x000000000000000000000000000000000000dEaD`): tx `0xd44b0771dcf082a142039fb445054d7db3f7c3e58639abfa2053d9b267724ed2`. This liquidity can never be withdrawn.
- For future additions, the creator decides case by case whether to keep, lock or burn the LP tokens, and announces it on X.

## Rehearsal (Base Sepolia, previous rule)

A rehearsal ran on the Base Sepolia testnet (chain ID 84532), contract `0x5f05a795B85F89597342D784D9b93Dd410F9b242`. It carried the previous creator rule, since replaced; it has no value. Details: `Deploiement-Sepolia.md`.

## Still to do

- [ ] Run `slither .`
- [x] Symbolic liquidity added, then 1,000 hSEC added and the LP burned (7 December 2026); add more regularly.

*A second gone never returns. Here, it leaves a trace.*

---

# Horolith — Proof of Time (version française)

> Chaque seconde naît une fois. Si personne ne l'attrape, elle est perdue pour toujours.

**Jouer dans le navigateur : [mehdidz13.github.io/horolith](https://mehdidz13.github.io/horolith/)** (compteur en direct des secondes perdues, une seconde attrapée en un clic avec MetaMask).

Contrat pour le réseau **Base**, en Solidity 0.8.26. Aucun administrateur, aucune pause, aucune fonction cachée : une fois déployé, personne ne peut le modifier.

## Contenu du dossier

| Fichier | Rôle |
| --- | --- |
| `src/Horolith.sol` | Le cœur : robinet à secondes, condensation, pionniers, robinets par palier, maturation, file d'ancienneté, Année forgée hors calendrier, part du créateur, paire officielle |
| `src/HorolithUnit.sol` | Les six jetons (hSEC, hMIN, hHOUR, hDAY, hMONTH, HORO) : ERC-20 sans décimales, maturation, refus des envois au contrat |
| `src/HorolithCalendar.sol` | Le calendrier du protocole : 360 jours publics (12 mois de 30 jours) et les jours hors calendrier, en heure UTC |
| `test/test_horolith.py` | 27 tests sur une EVM locale |
| `scripts/catch.mjs` | Script d'exemple pour attraper des secondes automatiquement (portefeuille dédié uniquement) |
| `remix/Horolith_remix.sol` | Version en un seul fichier, pour déployer avec Remix (même code que `src/`) |
| `test/helpers/TestHelpers.sol` | Contrats **réservés aux tests**, jamais déployés |
| `lib/openzeppelin-contracts/` | Les 5 fichiers d'OpenZeppelin 5.1.0 utilisés (licence MIT) |

## Les règles, telles que codées

1. **Robinet à secondes** : à chaque bloc, le premier appel à `catchSeconds()` reçoit les secondes de ce bloc (au plus 2 sur Base). Les secondes plus anciennes ne seront jamais créées, et l'événement `SecondsLost` en garde la trace. Une tentative perdue renvoie 0 sans échouer : ici, c'est une course ouverte, la première transaction exécutée gagne.
2. **Condensation** irréversible avec `condense(palier, nombre, ingrédients)` : 60 Secondes = 1 Minute, 60 Minutes = 1 Heure, 24 Heures = 1 Jour, 30 Jours = 1 Mois, 12 Mois = 1 Année (un Horolith).
3. **Pionniers** : un palier s'ouvre la première fois qu'on le crée à partir du palier juste en dessous. Ensuite, on peut y condenser depuis n'importe quelle unité inférieure et mélanger les unités. Le pionnier est inscrit pour toujours (`tierInfo`).
4. **Robinets par palier, à l'ancienneté** : 1 Minute par heure, 1 Heure par jour, 1 Jour par mois, 1 Mois par an. Toutes les 120 secondes d'un jour public, 21 secondes sont réservées aux paliers actifs (2 Minutes, 5 Heures, 4 Jours, 10 Mois) : le total reste exactement une seconde par seconde. *Les secondes se chassent, les unités s'attendent* : pendant la fenêtre d'un lot (la période qui suit celle qui l'a produit), les détenteurs mûrs s'inscrivent avec `participate(palier)`, quand ils veulent et dans n'importe quel ordre. À la fermeture, le lot va à celui qui détient l'unité depuis le plus longtemps ; `settle(palier)` le verse (n'importe qui peut l'appeler, et `participate` le fait aussi). Gagner remet la maturation à zéro : le gagnant repart en fin de file. Celui qui ne détient plus l'unité au moment du versement perd le lot. Sans candidat, le lot est perdu.
5. **Maturation** : pour s'inscrire à un robinet de palier, il faut détenir l'unité depuis une période de ce robinet (1 heure, 1 jour, 30 jours, 365 jours). Elle démarre quand l'adresse commence à détenir l'unité et repart de zéro après chaque gain. **Recevoir des unités en plus ne la remet pas à zéro** : personne ne peut bloquer un rival en lui envoyant une unité. S'envoyer son propre solde ne la remet pas à zéro non plus. Elle ne bloque jamais les échanges.
6. **Année** : pas de robinet. Elle se forge **seulement pendant les jours hors calendrier**, et **une seule Année dans le monde entier par année civile** (UTC). Le forgeron de chaque année est inscrit pour toujours (`yearForger`).
7. **La seconde du fondateur et le calendrier** : la dernière seconde de chaque minute (UTC) revient au créateur, **pour toujours** : 1 seconde sur 60. Elle n'appartient jamais au robinet à secondes et personne n'a besoin de l'attraper : elle s'accumule toute seule, et `payCreator()` verse au créateur, en hSEC, tout ce qui est dû (n'importe qui peut l'appeler, le créateur seul reçoit, le montant ne peut pas changer). Les secondes 1 à 59 de chaque minute sont pour tout le monde. Le calendrier compte 360 jours publics (12 mois de 30 jours), puis 5 jours hors calendrier (6 les années bissextiles), les seuls où l'Année peut être forgée ; hors la seconde du fondateur, ils vont entièrement au robinet à secondes.
8. **Paire officielle** : la paire hSEC/WETH est créée vide sur Uniswap v2 au déploiement et son adresse est inscrite (`officialPair`). Le contrat n'y met aucune liquidité. Rien n'empêche d'autres marchés d'exister : c'est simplement celle que le contrat reconnaît.

Toutes les règles sont aussi expliquées en commentaires dans le code, en anglais.

## Lancer les tests

Il faut Node.js et Python 3.

```bash
npm install
pip install "eth-tester[py-evm]" web3
node compile.js src/Horolith.sol test/helpers/TestHelpers.sol
python test/test_horolith.py
```

Résultat attendu : `27/27 tests reussis`.

Avec Foundry, `forge build` compile le projet tel quel. Pour une première analyse de sécurité automatique : `slither .`

## Ce qu'il faut savoir, sans détour

- **Le robinet à secondes est une course, les robinets de palier non.** Les secondes iront surtout à des robots : c'est le minerai. Pour les unités, la vitesse ne sert à rien : seule l'ancienneté compte.
- **Une adresse mûre n'est pas une personne.** Quelqu'un qui répartit 10 Minutes sur 10 adresses a 10 places dans la file. Chaque place immobilise une vraie unité : ça revient à jouer au prorata de ce qu'on tient, dans l'ordre d'ancienneté.
- **Une seconde sur 60 est au créateur, pour toujours** : la dernière de chaque minute, soit environ 1,67 % de tout le temps créé, qu'elle soit attrapée ou non. C'est la seule part réservée ; il n'y a pas d'administrateur, et la règle est écrite dans le code. Le créateur est aussi un détenteur comme les autres dans les files.
- **L'émission dépend de l'activité** : une seconde n'existe que si quelqu'un l'attrape dans son bloc.
- **Aucune promesse de valeur.** Le créateur n'apporte qu'une liquidité symbolique (environ un euro) sur la paire officielle. Toute liquidité supplémentaire vient des participants qui croient au projet. Aucun prix n'est garanti, soutenu ou défendu, et le créateur ne vend rien.

## Canaux officiels

- Code et documentation : ce dépôt.
- Annonces : canal Telegram [t.me/Horolith](https://t.me/Horolith) (annonces uniquement, seul le créateur y publie).
- X (Twitter) : [x.com/Horolith](https://x.com/Horolith) (annonces ; seul compte officiel).
- Méfie-toi des copies : tout canal, compte ou jeton qui n'est pas lié depuis ce README n'est pas officiel. Le créateur ne te demandera jamais ta phrase secrète ni ta clé privée.

## Engagements du fondateur

Le contrat donne au créateur une seconde sur soixante, pour toujours. Il ne peut pas l'empêcher de les vendre : le créateur prend donc ces engagements en public. Ce sont des promesses personnelles, non imposées par le code, que chacun peut vérifier on-chain à l'adresse du créateur `0x4Bf25Af80437B2a8c2175B876489d3d9FCE9A802`.

- **Réinvestir :** une partie des secondes du fondateur retourne régulièrement dans la paire officielle en liquidité, avec de l'ETH.
- **Vendre lentement :** le créateur ne vend jamais plus de 10 % de son solde de hSEC sur une période de 7 jours.
- **Rendre compte :** chaque ajout de liquidité et chaque vente est annoncé sur [x.com/Horolith](https://x.com/Horolith).

Ce n'est pas une promesse de valeur : cela limite seulement ce que fait le créateur lui-même.

## Comment attraper sa première seconde

Le plus simple est la page [mehdidz13.github.io/horolith](https://mehdidz13.github.io/horolith/) : connecte MetaMask sur Base et appuie sur « Catch a second ». Il faut un portefeuille (MetaMask) sur le réseau **Base** avec quelques centimes d'ETH. Pour appeler le contrat directement :

1. Ouvre [Remix](https://remix.ethereum.org), connecte MetaMask sur Base et charge le contrat à l'adresse `0x03261fB0a46Bd41da7Ea33af52a94e7100f63eBc` (fichier unique `remix/Horolith_remix.sol`, option « At Address »).
2. Appelle `catchSeconds()` et confirme dans ton portefeuille. Si tu es le premier du bloc, tu reçois les secondes de ce bloc (2 au plus) ; sinon l'appel renvoie 0.
3. Ajoute le jeton hSEC dans ton portefeuille pour voir ton solde : `0xbAdeF1454AC82889610d629993FAD20DDddd315a` (0 décimale).
4. Pour jouer la course automatiquement, voir [`scripts/catch.mjs`](scripts/catch.mjs). Utilise un portefeuille dédié avec quelques centimes d'ETH, jamais ton portefeuille principal.

**Liens.** [Contrat sur Blockscout](https://base.blockscout.com/address/0x03261fB0a46Bd41da7Ea33af52a94e7100f63eBc) · [Jeton hSEC](https://base.blockscout.com/token/0xbAdeF1454AC82889610d629993FAD20DDddd315a) · [Paire officielle Uniswap v2](https://base.blockscout.com/address/0xaEc11BC552e4786b97973027c150e04BCDC66886) · [DexScreener](https://dexscreener.com/base/0xaEc11BC552e4786b97973027c150e04BCDC66886)

**MetaMask peut afficher une alerte « adresse à risque » sur hSEC.** Le jeton est tout neuf et signalé par Blockaid, le service de sécurité utilisé par MetaMask ; un réexamen a été demandé. Son code est vérifié sur [Basescan](https://basescan.org/address/0xbAdeF1454AC82889610d629993FAD20DDddd315a#code). Vérifie que l'adresse est exactement `0xbAdeF1454AC82889610d629993FAD20DDddd315a` : les adresses officielles sont celles de ce README, et seulement elles.

**À lire avant tout.** C'est un jeton de joueur, sans aucune promesse de valeur. Le créateur n'apporte qu'une liquidité symbolique (environ 3 centimes) et ne vend rien. La plupart des nouveaux jetons tombent à zéro. Ne risque que ce que tu acceptes de perdre. Ceci n'est pas un conseil financier.

## Déployer

Le constructeur prend trois paramètres : l'adresse du **créateur** (qui recevra la seconde du fondateur), la **fabrique Uniswap v2** et le **WETH**.

**1. D'abord sur le réseau de test Base Sepolia** (gratuit), sans paire (`0x0`) :

```bash
forge create src/Horolith.sol:Horolith --rpc-url https://sepolia.base.org --account <ton-compte-foundry> --broadcast --constructor-args <adresse_createur> 0x0000000000000000000000000000000000000000 0x4200000000000000000000000000000000000006
```

**2. Puis sur Base**, avec la paire officielle :

| Paramètre | Adresse sur Base |
| --- | --- |
| Fabrique Uniswap v2 | `0x8909Dc15e40173Ff4699343b6eB8132c65e18eC6` |
| WETH | `0x4200000000000000000000000000000000000006` |

```bash
forge create src/Horolith.sol:Horolith --rpc-url https://mainnet.base.org --account <ton-compte-foundry> --broadcast --verify --constructor-args <adresse_createur> 0x8909Dc15e40173Ff4699343b6eB8132c65e18eC6 0x4200000000000000000000000000000000000006
```

Utilise un compte chiffré de Foundry (`cast wallet import`) : ne colle jamais ta clé privée en clair dans une commande, et ne la donne à personne.

Après le déploiement, les adresses des six jetons se lisent avec `unit(0)` à `unit(5)`.

## Déploiement réel (Base, mainnet)

Déployé le 5 décembre 2026 sur Base (ID 8453), avec Remix et MetaMask :

- Contrat Horolith : `0x03261fB0a46Bd41da7Ea33af52a94e7100f63eBc`
- Transaction de déploiement : `0xf575ab3a7408adbb27f3c78df200edcabf16046e1b34a08a1e5b6531d58196be` (bloc 66423524)
- Créateur : `0x4Bf25Af80437B2a8c2175B876489d3d9FCE9A802` (inscrit pour toujours)
- Constructeur : fabrique Uniswap v2 = `0x8909Dc15e40173Ff4699343b6eB8132c65e18eC6`, WETH = `0x4200000000000000000000000000000000000006`
- Paire officielle hSEC/WETH (créée vide, sans aucune liquidité) : `0xaEc11BC552e4786b97973027c150e04BCDC66886`
- Compilation : solc 0.8.26, EVM cancun, optimiseur 200 ; fichier unique `remix/Horolith_remix.sol`
- Code vérifié pour les sept contrats (cœur et six jetons) : correspondance exacte sur Sourcify, vérifiés sur Basescan ; le cœur l'est aussi sur Blockscout
- Détails et adresses des six jetons : `Deploiement-Base.md`

Les adresses ci-dessus sont les seules officielles. Toute autre adresse portant le même nom n'est pas liée à ce projet.

### Liquidité symbolique (5 décembre 2026)

La paire officielle contient **26 hSEC + 0,000025 ETH** (environ 3 centimes), ajoutés par le créateur via l'interface Uniswap, avec un prix de départ proche du coût d'attraper une seconde. Aucun prix n'est garanti, soutenu ni défendu ; chacun qui croit au projet peut ajouter de la liquidité. Détails : `Deploiement-Base.md`.

### Liquidité ajoutée et LP brûlés (7 décembre 2026)

- Le créateur a réclamé ses secondes de fondateur (`payCreator`, 3 428 hSEC) et ajouté **1 000 hSEC + 0,00136 ETH** à la paire officielle : transaction `0x38fe5ae158f967fb1f456d88f0638ed0ed94ed60397c6b4acadaea2bda41bd7c`. La réserve contenait alors 1 022 hSEC.
- **Tous les jetons LP du créateur ont été brûlés** (envoyés à `0x000000000000000000000000000000000000dEaD`) : transaction `0xd44b0771dcf082a142039fb445054d7db3f7c3e58639abfa2053d9b267724ed2`. Cette liquidité ne pourra jamais être retirée.
- Pour les ajouts suivants, le créateur décide au cas par cas de garder, verrouiller ou brûler les jetons LP, et l'annonce sur X.

## Répétition (Base Sepolia, ancienne règle)

Une répétition a eu lieu sur le réseau de test Base Sepolia (ID 84532), contrat `0x5f05a795B85F89597342D784D9b93Dd410F9b242`. Elle portait l'ancienne règle du créateur, depuis remplacée ; elle n'a aucune valeur. Détails : `Deploiement-Sepolia.md`.

## Ce qui reste à faire

- [ ] Lancer `slither .`
- [x] Liquidité symbolique ajoutée, puis 1 000 hSEC ajoutés et LP brûlés (7 décembre 2026) ; en ajouter régulièrement.

*Une seconde passée ne revient jamais. Ici, elle laisse une trace.*
