"""Tests du contrat Horolith sur une EVM locale (py-evm).

Lancer : python3 test/test_horolith.py   (apres `node compile.js ...`, voir README)
"""
import json
import sys
import traceback

from eth_tester import EthereumTester, PyEVMBackend
from eth_tester.exceptions import TransactionFailed
from web3 import Web3, EthereumTesterProvider
from web3.logs import DISCARD

BUILD = json.load(open("build.json"))
SEC, MIN, HOUR, DAY, MONTH, YEAR = range(6)
D = 86400
JAN1_2026 = 1767225600
JAN1_2027 = 1798761600
JAN1_2028 = 1830297600
JAN1_2029 = 1861920000  # 2028 est bissextile : 366 jours
DEC1_2026 = JAN1_2026 + 334 * D

# The tests start on 1 Dec 2026. py-evm stamps new blocks with the real clock, so once that date is
# past the chain could not travel "back" to it. Pin the chain clock before the start date so the
# tests give the same result whatever day they are run.
import eth._utils.headers as _eth_headers

_eth_headers.eth_now = lambda: DEC1_2026 - 1000
HOLIDAY_2026 = JAN1_2026 + 360 * D  # 27 decembre 2026 : debut des jours hors calendrier


def artifact(name):
    for _, contracts in BUILD.items():
        if name in contracts:
            c = contracts[name]
            return c["abi"], c["evm"]["bytecode"]["object"]
    raise KeyError(name)


class Env:
    def __init__(self, start=DEC1_2026 + 10, harness=False, factory=False):
        genesis = PyEVMBackend.generate_genesis_params(overrides={"timestamp": DEC1_2026 - 1000})
        self.et = EthereumTester(PyEVMBackend(genesis_parameters=genesis))
        self.w3 = Web3(EthereumTesterProvider(self.et))
        self.a = self.w3.eth.accounts
        self.creator = self.a[9]
        self.next_ts = start
        factory_addr = "0x" + "00" * 20
        weth = "0x" + "00" * 20
        if factory:
            abi, bc = artifact("MockFactory")
            self.factory = self._deploy(abi, bc)
            factory_addr = self.factory.address
            weth = "0x4200000000000000000000000000000000000006"
        if harness:
            abi, bc = artifact("HorolithHarness")
            self.h = self._deploy(abi, bc, self.creator, at=start)
        else:
            abi, bc = artifact("Horolith")
            self.h = self._deploy(abi, bc, self.creator, factory_addr, weth, at=start)
        self.start = self.w3.eth.get_block("latest").timestamp
        uabi, _ = artifact("HorolithUnit")
        self.units = [self.w3.eth.contract(address=self.h.functions.unit(i).call(), abi=uabi) for i in range(6)]

    def _deploy(self, abi, bc, *args, at=None):
        if at is not None:
            self.set_time(at)
        c = self.w3.eth.contract(abi=abi, bytecode=bc)
        tx = c.constructor(*args).transact({"from": self.a[0], "gas": 15_000_000})
        r = self.w3.eth.get_transaction_receipt(tx)
        return self.w3.eth.contract(address=r.contractAddress, abi=abi)

    def now(self):
        return self.w3.eth.get_block("latest").timestamp

    def set_time(self, t):
        """La prochaine transaction sera minee a l'horodatage t."""
        if t <= self.now():
            raise ValueError(f"temps deja passe : {t} <= {self.now()}")
        self.et.time_travel(t)

    def tx(self, fn, sender, at=None):
        if at is not None:
            self.set_time(at)
        h = fn.transact({"from": sender, "gas": 3_000_000})
        r = self.w3.eth.get_transaction_receipt(h)
        assert r.status == 1, "transaction annulee de facon inattendue"
        return r

    def bal(self, tier, who):
        return self.units[tier].functions.balanceOf(who).call()

    def reverts(self, fn, sender, at=None, contains=None):
        if at is not None:
            self.set_time(at)
        try:
            h = fn.transact({"from": sender, "gas": 3_000_000})
        except (TransactionFailed, Exception):  # noqa: BLE001
            return True
        return self.w3.eth.get_transaction_receipt(h).status == 0


def selector(err):
    return Web3.keccak(text=err)[:4].hex()


# ------------------------------------------------------------------------------------------
TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


@test
def calendrier_et_jours_feries():
    e = Env()
    h = e.h
    f = lambda t: h.functions.isSecondsFaucetSecond(t).call()
    # Un jour public : toutes les secondes libres vont au robinet, sauf celle qui clot la minute
    assert f(DEC1_2026 + 100 * 120 + 50) is True
    assert f(DEC1_2026 + 59) is False and f(DEC1_2026 + 60) is True
    # Les jours hors calendrier ne sont plus fermes : tout va au robinet, sauf la seconde du fondateur
    assert f(HOLIDAY_2026 + 5) is True
    assert f(HOLIDAY_2026 - 60) is True
    assert f(JAN1_2027) is True
    assert f(HOLIDAY_2026 + 59) is False and f(HOLIDAY_2026 + 119) is False
    assert f(HOLIDAY_2026 + 58) is True and f(HOLIDAY_2026 + 120) is True
    # 2028 bissextile : les jours hors calendrier commencent toujours au 361e jour, et rien n'y est ferme
    assert f(JAN1_2028 + 360 * D) is True
    assert f(JAN1_2028 + 360 * D - 2) is True
    assert f(JAN1_2028 + 360 * D - 1) is False  # c'est la seconde 59 d'une minute


@test
def calendrier_compare_a_python_sur_deux_siecles():
    import datetime
    import random
    e = Env()
    abi, bc = artifact("CalendarProbe")
    cal = e._deploy(abi, bc)
    utc = datetime.timezone.utc
    for y in range(1971, 2201):
        ref = int(datetime.datetime(y, 1, 1, tzinfo=utc).timestamp())
        assert cal.functions.jan1(y).call() == ref, y
    rnd = random.Random(42)
    for _ in range(400):
        t = rnd.randrange(31_536_000, 7_258_118_400)  # 1971 a 2200
        dt = datetime.datetime.fromtimestamp(t, tz=utc)
        y, d = cal.functions.yearAndDay(t).call()
        assert (y, d) == (dt.year, dt.timetuple().tm_yday - 1), (t, y, d, dt)
    # Bords d'annee : derniere seconde et premiere seconde
    for y in (2027, 2028, 2100):
        j = int(datetime.datetime(y, 1, 1, tzinfo=utc).timestamp())
        assert cal.functions.yearAndDay(j).call() == [y, 0]
        assert cal.functions.yearAndDay(j - 1).call()[0] == y - 1


@test
def robinet_premier_par_bloc_et_temps_perdu():
    e = Env()
    m1, m2 = e.a[1], e.a[2]
    t = e.start + 2
    # Deux mineurs dans le meme bloc : seul le premier gagne, le second recoit 0 sans erreur
    e.et.disable_auto_mine_transactions()
    e.set_time(t)
    h1 = e.h.functions.catchSeconds().transact({"from": m1, "gas": 300000})
    h2 = e.h.functions.catchSeconds().transact({"from": m2, "gas": 300000})
    e.et.mine_blocks(1)
    e.et.enable_auto_mine_transactions()
    r1 = e.w3.eth.get_transaction_receipt(h1)
    r2 = e.w3.eth.get_transaction_receipt(h2)
    assert r1.status == 1 and r2.status == 1, "une tentative perdue ne doit pas echouer"
    assert e.bal(SEC, m1) == 2, e.bal(SEC, m1)
    assert e.bal(SEC, m2) == 0
    # Longue absence : seules les 2 dernieres secondes sont attrapees, le reste est perdu
    r = e.tx(e.h.functions.catchSeconds(), m2, at=t + 1000)
    assert e.bal(SEC, m2) == 2
    lost = e.h.events.SecondsLost().process_receipt(r, errors=DISCARD)
    assert len(lost) == 1 and (lost[0].args.fromSecond, lost[0].args.toSecond) == (t + 1, t + 998)
    assert e.h.functions.timeSaved().call() == 4


@test
def jours_feries_ouverts_au_robinet_sauf_la_seconde_du_fondateur():
    e = Env(harness=True)
    p = e.a[1]
    open_minute(e, p)
    # Bloc t : secondes t-1 et t. Ici t-1 = 3599 clot une minute : il reste 1 seconde au robinet
    e.tx(e.h.functions.catchSeconds(), e.a[1], at=HOLIDAY_2026 + 3600)
    assert e.bal(SEC, e.a[1]) == 1, "la seconde 59 est celle du fondateur"
    # Un bloc ordinaire : 2 secondes, meme dans un creneau de palier (les paliers dorment les jours feries)
    e.tx(e.h.functions.catchSeconds(), e.a[2], at=HOLIDAY_2026 + 3611)
    assert e.bal(SEC, e.a[2]) == 2
    s0 = HOLIDAY_2026 + 3720
    assert s0 % 120 == 0
    assert e.h.functions.isSecondsFaucetSecond(s0).call() is True
    assert e.h.functions.isSecondsFaucetSecond(s0 + 1).call() is True
    assert e.h.functions.isSecondsFaucetSecond(s0 + 59).call() is False


@test
def la_seconde_du_fondateur_s_accumule_toute_seule():
    e = Env(harness=True)  # lancement le 1er decembre 2026 a 00:00:10
    p, c = e.a[1], e.creator
    t0 = e.start
    assert e.h.functions.creatorDue().call() == 0
    assert e.reverts(e.h.functions.payCreator(), p, at=t0 + 40), "aucune minute close : rien a payer"
    # Une heure plus tard : 60 minutes closes, sans que personne n'ait attrape quoi que ce soit
    e.tx(e.h.functions.payCreator(), p, at=t0 + 3590)  # t0 + 3590 = 3600 pile : 60 secondes 59 passees
    assert e.bal(SEC, c) == 60 and e.h.functions.timeSaved().call() == 60
    assert e.h.functions.creatorPaidUntil().call() == e.now()
    assert e.reverts(e.h.functions.payCreator(), p), "rien de plus a payer dans la meme minute"
    # Un jour de plus : exactement 1 seconde par minute, jamais plus
    e.tx(e.h.functions.payCreator(), e.a[5], at=t0 + 86400 + 100)
    assert e.bal(SEC, c) == (e.now() + 1) // 60 - t0 // 60  # une par minute close depuis le lancement
    assert e.bal(SEC, p) == 0 and e.bal(SEC, e.a[5]) == 0, "l'appelant ne recoit rien"


@test
def la_seconde_du_fondateur_commence_au_lancement():
    # Lancement a la seconde 59 d'une minute : cette toute premiere seconde est deja au fondateur
    e = Env(start=DEC1_2026 + 59)
    assert e.start == DEC1_2026 + 59
    e.tx(e.h.functions.payCreator(), e.a[1], at=DEC1_2026 + 60)
    assert e.bal(SEC, e.creator) == 1
    # Lancement a la seconde 0 : la seconde 59 d'avant n'existe pas, rien n'est du avant le lancement
    e2 = Env(start=DEC1_2026 + 60)
    assert e2.h.functions.creatorDue().call() == 0
    assert e2.reverts(e2.h.functions.payCreator(), e2.a[1], at=DEC1_2026 + 118)
    e2.tx(e2.h.functions.payCreator(), e2.a[1], at=DEC1_2026 + 119)
    assert e2.bal(SEC, e2.creator) == 1


@test
def faucet_et_fondateur_se_partagent_le_temps_sans_chevauchement():
    """Toutes les secondes d'une heure : 59 sur 60 au robinet, 1 sur 60 au fondateur, jamais les deux."""
    e = Env(harness=True)
    free = [s for s in range(DEC1_2026 + 7200, DEC1_2026 + 7200 + 3600) if e.h.functions.isSecondsFaucetSecond(s).call()]
    assert len(free) == 3600 - 60
    assert all(s % 60 != 59 for s in free)
    # Aussi un jour ferie et une annee bissextile
    for base in (HOLIDAY_2026 + 1000, JAN1_2028 + 360 * D + 5 * D - 7000):
        n = sum(1 for s in range(base, base + 600) if e.h.functions.isSecondsFaucetSecond(s).call())
        assert n == 600 - 10, n


@test
def chaque_seconde_va_au_robinet_ou_au_fondateur_jamais_aux_deux():
    """Un bloc toutes les 2 secondes pendant 20 minutes : tout le temps est compte, une seule fois."""
    e = Env()
    m, t0 = e.a[1], e.start
    t = t0 + 1
    while t <= t0 + 1200:
        e.tx(e.h.functions.catchSeconds(), m, at=t)
        t += 2
    last = e.now()
    e.tx(e.h.functions.payCreator(), e.a[2], at=last + 1)
    last = e.now()
    caught, founder = e.bal(SEC, m), e.bal(SEC, e.creator)
    covered = last - t0 + 1  # secondes [t0, last]
    # Le robinet couvre [t0, t_dernier_bloc] ; le fondateur [t0, last]
    assert founder == (last + 1) // 60 - t0 // 60
    seconds_caught_range = [s for s in range(t0, e.h.functions.lastProcessedSecond().call() + 1)]
    expected_faucet = sum(1 for s in seconds_caught_range if s % 60 != 59)
    # Seuls les blocs attrapes comptent : un bloc sur deux commence a t-1, donc tout est couvert
    assert caught == expected_faucet, (caught, expected_faucet)
    assert e.h.functions.timeSaved().call() == caught + founder
    assert caught + founder <= covered


@test
def condensation_pionnier_et_ouverture():
    e = Env(harness=True)
    p, x = e.a[1], e.a[2]
    e.tx(e.h.functions.testMint(SEC, p, 7200), e.a[0])
    e.tx(e.h.functions.testMint(SEC, x, 7200), e.a[0])
    # Pas de saut tant que l'Heure n'est pas ouverte
    assert e.reverts(e.h.functions.condense(HOUR, 1, [3600, 0, 0, 0, 0]), x)
    # Le pionnier ouvre la Minute
    r = e.tx(e.h.functions.condense(MIN, 60, [3600, 0, 0, 0, 0]), p)
    assert e.bal(MIN, p) == 60 and e.bal(SEC, p) == 3600
    opened, pioneer, at, active_from = e.h.functions.tierInfo(MIN).call()
    assert opened and pioneer == p
    assert active_from % 3600 == 0 and active_from > at, "robinet actif a l'heure suivante"
    # Il ouvre l'Heure par le chemin strict
    e.tx(e.h.functions.condense(HOUR, 1, [0, 60, 0, 0, 0]), p)
    assert e.bal(HOUR, p) == 1 and e.bal(MIN, p) == 0
    # Maintenant, un autre peut sauter des paliers et melanger les unites
    e.tx(e.h.functions.testMint(MIN, x, 30), e.a[0])
    e.tx(e.h.functions.condense(HOUR, 1, [1800, 30, 0, 0, 0]), x)
    assert e.bal(HOUR, x) == 1 and e.bal(SEC, x) == 7200 - 1800 and e.bal(MIN, x) == 0
    # Mauvaise quantite refusee
    assert e.reverts(e.h.functions.condense(HOUR, 1, [3599, 0, 0, 0, 0]), x)
    # Ingredient d'un palier egal ou superieur refuse
    assert e.reverts(e.h.functions.condense(HOUR, 1, [0, 0, 1, 0, 0]), x)


@test
def une_seule_annee_forgee_hors_calendrier_par_annee_civile():
    e = Env(harness=True)
    p, q = e.a[1], e.a[2]
    e.tx(e.h.functions.testMint(MONTH, p, 36), e.a[0])
    e.tx(e.h.functions.testMint(MONTH, q, 12), e.a[0])
    assert e.reverts(e.h.functions.condense(YEAR, 1, [0, 0, 0, 0, 12]), p), "forge fermee en jour public"
    assert e.reverts(e.h.functions.condense(YEAR, 2, [0, 0, 0, 0, 24]), p, at=HOLIDAY_2026 + 10)
    e.tx(e.h.functions.condense(YEAR, 1, [0, 0, 0, 0, 12]), p)
    assert e.bal(YEAR, p) == 1 and e.h.functions.yearForger(2026).call() == p
    assert e.reverts(e.h.functions.condense(YEAR, 1, [0, 0, 0, 0, 12]), q), "deuxieme Annee la meme annee"
    assert e.bal(MONTH, q) == 12, "le perdant garde ses Mois"
    assert e.reverts(e.h.functions.condense(YEAR, 1, [0, 0, 0, 0, 12]), q, at=JAN1_2027 + 10)
    e.tx(e.h.functions.condense(YEAR, 1, [0, 0, 0, 0, 12]), q, at=JAN1_2027 + 360 * D + 10)
    assert e.h.functions.yearForger(2027).call() == q
    assert e.h.functions.tierInfo(YEAR).call()[1] == p


@test
def on_ne_rend_pas_le_temps_au_temps():
    e = Env(harness=True)
    p, q = e.a[1], e.a[2]
    e.tx(e.h.functions.testMint(SEC, p, 10), e.a[0])
    assert e.reverts(e.units[SEC].functions.transfer(e.h.address, 1), p)
    e.tx(e.units[SEC].functions.transfer(q, 3), p)
    assert e.bal(SEC, q) == 3
    assert e.units[SEC].functions.decimals().call() == 0


def open_minute(e, pioneer):
    e.tx(e.h.functions.testMint(SEC, pioneer, 60), e.a[0])
    e.tx(e.h.functions.condense(MIN, 1, [60, 0, 0, 0, 0]), pioneer)
    return e.h.functions.tierInfo(MIN).call()[3]


@test
def robinet_a_minutes_le_plus_ancien_gagne():
    e = Env(harness=True)
    p, x, y = e.a[1], e.a[2], e.a[3]
    active = open_minute(e, p)
    # Avant que le robinet soit actif pour une heure complete : rien
    assert e.reverts(e.h.functions.participate(MIN), p, at=active + 10)
    # Les 2 premieres secondes de chaque fenetre de 120 s sont desormais reservees
    assert e.h.functions.isSecondsFaucetSecond(active + 1).call() is False
    assert e.h.functions.isSecondsFaucetSecond(active + 2).call() is True
    assert e.h.functions.isSecondsFaucetSecond(active - 120).call() is True
    e.tx(e.h.functions.testMint(MIN, x, 1), e.a[0], at=active + 20)
    # Fenetre du premier lot (l'heure [active, active+1h)) : x mur, s'inscrit le premier
    e.set_time(active + 3600 + 30)
    assert e.reverts(e.h.functions.participate(MIN), y), "pas detenteur"
    e.tx(e.h.functions.participate(MIN), x)
    assert e.h.functions.pendingRelease(MIN).call()[2] == x
    # Le pionnier, plus ancien, arrive plus tard et passe devant
    e.tx(e.h.functions.participate(MIN), p)
    assert e.h.functions.pendingRelease(MIN).call()[2] == p
    # x ne repasse pas devant
    e.tx(e.h.functions.participate(MIN), x)
    assert e.h.functions.pendingRelease(MIN).call()[2] == p
    # Tant que la fenetre est ouverte, rien n'est verse
    e.tx(e.h.functions.settle(MIN), y)
    assert e.bal(MIN, p) == 1
    # Fenetre fermee : n'importe qui verse le lot au plus ancien
    e.tx(e.h.functions.settle(MIN), y, at=active + 7200 + 5)
    assert e.bal(MIN, p) == 2 and e.bal(MIN, x) == 1
    # Gagner renvoie en fin de file
    assert e.h.functions.isMature(MIN, p).call() is False
    assert e.reverts(e.h.functions.participate(MIN), p)
    # La maturation ne bloque pas les echanges
    e.tx(e.units[MIN].functions.transfer(y, 1), p)
    assert e.h.functions.isMature(MIN, y).call() is False
    # Lot suivant : x est maintenant le plus ancien
    e.tx(e.h.functions.participate(MIN), x)
    e.tx(e.h.functions.settle(MIN), y, at=active + 3 * 3600 + 5)
    assert e.bal(MIN, x) == 2
    # Un lot sans candidat est perdu : 3 heures plus tard, seul le lot de l'heure precedente compte
    e.set_time(active + 6 * 3600 + 10)
    e.tx(e.h.functions.testMint(SEC, p, 0), e.a[0])
    rel = e.h.functions.currentRelease(MIN).call()
    assert rel[0] and rel[2] == active + 5 * 3600, rel


@test
def le_gagnant_qui_a_vendu_son_unite_perd_le_lot():
    e = Env(harness=True)
    p, x = e.a[1], e.a[2]
    active = open_minute(e, p)
    e.tx(e.h.functions.participate(MIN), p, at=active + 3600 + 10)
    e.tx(e.units[MIN].functions.transfer(x, 1), p)
    saved = e.h.functions.timeSaved().call()
    r = e.tx(e.h.functions.settle(MIN), x, at=active + 7200 + 5)
    assert e.bal(MIN, p) == 0 and e.bal(MIN, x) == 1
    assert len(e.h.events.ReleaseLost().process_receipt(r, errors=DISCARD)) == 1
    assert e.h.functions.timeSaved().call() == saved
    assert e.h.functions.pendingRelease(MIN).call()[0] is False


@test
def impossible_de_bloquer_un_rival_en_lui_envoyant_une_unite():
    e = Env(harness=True)
    p, rival, attacker = e.a[1], e.a[2], e.a[3]
    active = open_minute(e, p)
    e.tx(e.h.functions.testMint(MIN, rival, 1), e.a[0])
    e.tx(e.h.functions.testMint(MIN, attacker, 5), e.a[0])
    # Juste avant la liberation, l'attaquant envoie une Minute au rival
    e.tx(e.units[MIN].functions.transfer(rival, 1), attacker, at=active + 3600 + 5)
    assert e.h.functions.isMature(MIN, rival).call() is True, "le cadeau ne doit pas bloquer le rival"
    e.tx(e.h.functions.participate(MIN), rival)
    e.tx(e.h.functions.settle(MIN), rival, at=active + 7200 + 5)
    assert e.bal(MIN, rival) == 3
    # Faire voyager une unite vers une adresse neuve oblige a attendre
    fresh = e.a[4]
    e.tx(e.units[MIN].functions.transfer(fresh, 1), attacker)
    assert e.h.functions.isMature(MIN, fresh).call() is False


@test
def l_ordre_dans_le_bloc_ne_compte_pas():
    e = Env(harness=True)
    p, x = e.a[1], e.a[2]
    active = open_minute(e, p)
    e.tx(e.h.functions.testMint(MIN, x, 1), e.a[0])
    t = active + 3600 + 3700  # x et p murs ; p est le plus ancien
    e.et.disable_auto_mine_transactions()
    e.set_time(t)
    h1 = e.h.functions.participate(MIN).transact({"from": x, "gas": 300000})
    h2 = e.h.functions.participate(MIN).transact({"from": p, "gas": 300000})
    e.et.mine_blocks(1)
    e.et.enable_auto_mine_transactions()
    assert e.w3.eth.get_transaction_receipt(h1).status == 1
    assert e.w3.eth.get_transaction_receipt(h2).status == 1
    e.tx(e.h.functions.settle(MIN), x, at=active + 3 * 3600 + 5)
    assert e.bal(MIN, p) == 2 and e.bal(MIN, x) == 1, "le plus ancien gagne, meme arrive second"
    e.tx(e.h.functions.settle(MIN), x)
    assert e.bal(MIN, p) == 2, "un seul lot"


@test
def conservation_une_seconde_par_seconde():
    """Avec tous les paliers ouverts, une heure publique : 3 600 secondes reparties sans en creer."""
    e = Env(harness=True, start=JAN1_2027 + 10)
    p = e.a[1]
    # Ouvre Minute, Heure, Jour, Mois par le chemin strict
    e.tx(e.h.functions.testMint(SEC, p, 60), e.a[0])
    e.tx(e.h.functions.condense(MIN, 1, [60, 0, 0, 0, 0]), p)
    e.tx(e.h.functions.testMint(MIN, p, 60), e.a[0])
    e.tx(e.h.functions.condense(HOUR, 1, [0, 60, 0, 0, 0]), p)
    e.tx(e.h.functions.testMint(HOUR, p, 24), e.a[0])
    e.tx(e.h.functions.condense(DAY, 1, [0, 0, 24, 0, 0]), p)
    e.tx(e.h.functions.testMint(DAY, p, 30), e.a[0])
    e.tx(e.h.functions.condense(MONTH, 1, [0, 0, 0, 30, 0]), p)
    # En 2028, tout est actif. Une heure publique quelconque :
    h0 = JAN1_2028 + 40 * D + 5 * 3600
    free = sum(1 for s in range(h0, h0 + 3600) if e.h.functions.isSecondsFaucetSecond(s).call())
    # 60 s de Minutes, 150 d'Heures, 120 de Jours, 300 de Mois, et 60 secondes du fondateur
    assert free == 3600 - 60 - 150 - 120 - 300 - 60, free
    # Et chaque robinet a bien un lot a la periode suivante
    e.set_time(h0 + 3600 + 1)
    e.tx(e.h.functions.testMint(SEC, p, 0), e.a[0])
    assert e.h.functions.currentRelease(MIN).call()[0] is True
    assert e.h.functions.currentRelease(HOUR).call()[0] is True
    assert e.h.functions.currentRelease(DAY).call()[0] is True


@test
def pas_de_lot_pour_une_heure_feriee():
    e = Env(harness=True)
    p = e.a[1]
    open_minute(e, p)
    e.set_time(HOLIDAY_2026 + 3 * 3600 + 5)
    e.tx(e.h.functions.testMint(SEC, p, 0), e.a[0])
    assert e.h.functions.currentRelease(MIN).call()[0] is False
    assert e.reverts(e.h.functions.participate(MIN), p)


@test
def robinet_a_mois_annuel():
    e = Env(harness=True, start=JAN1_2027 + 10)
    p = e.a[1]
    e.tx(e.h.functions.testMint(DAY, p, 30), e.a[0])
    e.tx(e.h.functions.condense(MONTH, 1, [0, 0, 0, 30, 0]), p)
    # Robinet actif au 1er janvier 2028 ; le lot de 2028 s'ouvre au debut des jours hors calendrier
    hol_2028 = JAN1_2028 + 360 * D
    assert e.reverts(e.h.functions.participate(MONTH), p, at=hol_2028 - 10)
    e.tx(e.h.functions.participate(MONTH), p, at=hol_2028 + 10)
    e.tx(e.h.functions.settle(MONTH), p)
    assert e.bal(MONTH, p) == 1, "fenetre encore ouverte"
    e.tx(e.h.functions.settle(MONTH), p, at=JAN1_2029 + 360 * D + 10)
    assert e.bal(MONTH, p) == 2
    assert e.reverts(e.h.functions.participate(MONTH), p), "maturation d'un an remise a zero"


@test
def paire_officielle_inscrite():
    e = Env(factory=True)
    assert e.h.functions.officialPair().call().lower() == "0x000000000000000000000000000000000000beef"
    assert e.factory.functions.lastA().call() == e.units[SEC].address


@test
def noms_et_symboles():
    e = Env()
    names = [u.functions.symbol().call() for u in e.units]
    assert names == ["hSEC", "hMIN", "hHOUR", "hDAY", "hMONTH", "HORO"], names


@test
def s_envoyer_son_solde_a_soi_meme_ne_remet_pas_la_maturation():
    e = Env(harness=True)
    p, spender = e.a[1], e.a[2]
    active = open_minute(e, p)
    e.set_time(active + 3600 + 5)
    assert e.h.functions.isMature(MIN, p).call() is True
    # Transfert de tout le solde vers soi-meme
    e.tx(e.units[MIN].functions.transfer(p, e.bal(MIN, p)), p)
    assert e.h.functions.isMature(MIN, p).call() is True
    # Un tiers autorise (routeur, etc.) ne peut pas non plus la remettre a zero
    e.tx(e.units[MIN].functions.approve(spender, 2**256 - 1), p)
    e.tx(e.units[MIN].functions.transferFrom(p, p, e.bal(MIN, p)), spender)
    assert e.h.functions.isMature(MIN, p).call() is True
    e.tx(e.h.functions.participate(MIN), p)
    # Vider son solde puis le reprendre : la maturation repart (1 -> 0 -> 1)
    x = e.a[3]
    e.tx(e.h.functions.testMint(MIN, x, 1), e.a[0], at=active + 3 * 3600)
    e.tx(e.units[MIN].functions.transfer(e.a[4], 1), x)
    e.tx(e.units[MIN].functions.transfer(x, 1), e.a[4])
    assert e.h.functions.isMature(MIN, x).call() is False


@test
def on_ne_peut_pas_envoyer_une_unite_au_jeton_lui_meme():
    e = Env(harness=True)
    p = e.a[1]
    e.tx(e.h.functions.testMint(SEC, p, 5), e.a[0])
    assert e.reverts(e.units[SEC].functions.transfer(e.units[SEC].address, 1), p)
    assert e.bal(SEC, p) == 5


@test
def pas_de_jour_mort_pour_le_mois_apres_une_annee_bissextile():
    e = Env(harness=True, start=JAN1_2027 + 10)
    p = e.a[1]
    e.tx(e.h.functions.testMint(DAY, p, 30), e.a[0])
    e.tx(e.h.functions.condense(MONTH, 1, [0, 0, 0, 30, 0]), p)
    hol_2029 = JAN1_2029 + 360 * D  # 27 decembre 2029 ; 2028 etait bissextile
    # 26 decembre 2029, dernier jour public : le lot de 2028 est encore ouvert
    e.tx(e.h.functions.participate(MONTH), p, at=hol_2029 - 12 * 3600)
    assert e.h.functions.pendingRelease(MONTH).call()[:3] == [True, 2028, p]
    # Au debut des jours hors calendrier 2029, c'est le lot de 2029 qui prend le relais
    e.tx(e.h.functions.settle(MONTH), e.a[2], at=hol_2029 + 5)
    assert e.bal(MONTH, p) == 2
    assert e.h.functions.currentRelease(MONTH).call()[1] == 2029


@test
def le_createur_ne_peut_pas_etre_l_adresse_nulle():
    e = Env()
    abi, bc = artifact("Horolith")
    c = e.w3.eth.contract(abi=abi, bytecode=bc)
    zero = "0x" + "00" * 20
    weth = "0x4200000000000000000000000000000000000006"
    for args in ((zero, zero, zero), (e.creator, e.h.address, zero)):
        try:
            h = c.constructor(*args).transact({"from": e.a[0], "gas": 15_000_000})
            assert e.w3.eth.get_transaction_receipt(h).status == 0, args
        except (TransactionFailed, Exception) as ex:  # noqa: BLE001
            if isinstance(ex, AssertionError):
                raise
    # Une creation normale passe toujours
    h = c.constructor(e.creator, zero, weth).transact({"from": e.a[0], "gas": 15_000_000})
    assert e.w3.eth.get_transaction_receipt(h).status == 1


@test
def invariant_temps_sauve_egal_valeur_de_tous_les_jetons():
    """Sans aucun raccourci de test : robinet, condensation, lot de palier, jours feries."""
    e = Env(start=HOLIDAY_2026 - 2 * 3600)
    p, q = e.a[1], e.a[2]
    sizes = [e.h.functions.unitSize(i).call() for i in range(6)]

    def check():
        total = sum(u.functions.totalSupply().call() * sizes[i] for i, u in enumerate(e.units))
        saved = e.h.functions.timeSaved().call()
        assert saved == total, (saved, total)
        assert saved <= e.now() - e.start + 1  # secondes [start, now] incluses

    t = e.now() + 1
    while e.bal(SEC, p) < 60:
        e.tx(e.h.functions.catchSeconds(), p, at=t)
        t += 2
    check()
    e.tx(e.h.functions.condense(MIN, 1, [60, 0, 0, 0, 0]), p, at=t)
    check()
    active = e.h.functions.tierInfo(MIN).call()[3]
    for k in range(30):
        e.tx(e.h.functions.catchSeconds(), q, at=active + 3600 + 2 * k + 1)
    e.tx(e.h.functions.participate(MIN), p)
    e.tx(e.h.functions.settle(MIN), q, at=active + 7200 + 5)
    assert e.bal(MIN, p) == 2  # celle du pionnier + celle du robinet
    check()
    pay_at = HOLIDAY_2026 + 5000
    e.tx(e.h.functions.payCreator(), q, at=pay_at)
    due = (pay_at + 1) // 60 - e.start // 60  # secondes 59 dans [start, pay_at]
    assert e.bal(SEC, e.creator) == due and due > 100, due
    check()
    e.tx(e.h.functions.catchSeconds(), q, at=HOLIDAY_2026 + 5100)
    check()
    e.tx(e.h.functions.payCreator(), p, at=HOLIDAY_2026 + 5200)
    check()


@test
def robinet_a_jours_fenetre_de_30_jours_a_cheval_sur_le_nouvel_an():
    """Le lot du 12e mois s'ouvre au debut des jours hors calendrier et reste ouvert 30 jours."""
    e = Env(harness=True)  # 1er decembre 2026
    p = e.a[1]
    e.tx(e.h.functions.testMint(HOUR, p, 24), e.a[0])
    e.tx(e.h.functions.condense(DAY, 1, [0, 0, 24, 0, 0]), p)
    assert e.h.functions.tierInfo(DAY).call()[3] == JAN1_2027
    open_from = JAN1_2027 + 360 * D  # 27 decembre 2027
    lot = 2027 * 12 + 11

    def rel(t):
        e.set_time(t)
        e.tx(e.h.functions.testMint(SEC, p, 0), e.a[0])
        return e.h.functions.currentRelease(DAY).call()

    assert rel(open_from - 1)[:2] == [True, 2027 * 12 + 10]
    assert rel(open_from)[:2] == [True, lot]
    # 1er janvier 2028 : toujours ouvert, et on peut s'inscrire
    assert rel(JAN1_2028 + 10)[:2] == [True, lot]
    e.tx(e.h.functions.participate(DAY), p)
    # Derniere seconde de la fenetre : 30 jours pile apres l'ouverture
    assert rel(open_from + 30 * D - 1)[:2] == [True, lot]
    # Puis 5 jours sans lot : ceux des jours hors calendrier, qui n'ont rien produit
    assert rel(open_from + 30 * D)[0] is False
    e.tx(e.h.functions.settle(DAY), e.a[2])
    assert e.bal(DAY, p) == 2
    # Le lot du 1er mois 2028 s'ouvre au debut du 2e mois
    assert rel(JAN1_2028 + 30 * D)[:2] == [True, 2028 * 12]


@test
def robinet_a_mois_premier_lot_apres_une_annee_complete_reservee():
    """Ouvert en 2026 : reservations des le 1er janvier 2027, premier lot (2027) au 27 decembre 2027."""
    e = Env(harness=True)
    p = e.a[1]
    e.tx(e.h.functions.testMint(DAY, p, 30), e.a[0])
    e.tx(e.h.functions.condense(MONTH, 1, [0, 0, 0, 30, 0]), p)
    assert e.h.functions.tierInfo(MONTH).call()[3] == JAN1_2027
    # Courant 2027, le seul lot existant est celui de 2026, jamais finance : refuse
    assert e.reverts(e.h.functions.participate(MONTH), p, at=JAN1_2027 + 100 * D)
    # Le lot de 2027 (finance du 1er janvier au 26 decembre 2027) s'ouvre le 27 decembre 2027
    e.tx(e.h.functions.participate(MONTH), p, at=JAN1_2027 + 360 * D + 10)
    assert e.h.functions.pendingRelease(MONTH).call()[:3] == [True, 2027, p]


def main():
    ok = 0
    for t in TESTS:
        try:
            t()
            print(f"  OK   {t.__name__}")
            ok += 1
        except Exception:  # noqa: BLE001
            print(f"  ECHEC {t.__name__}")
            traceback.print_exc()
    print(f"\n{ok}/{len(TESTS)} tests reussis")
    sys.exit(0 if ok == len(TESTS) else 1)


if __name__ == "__main__":
    main()
