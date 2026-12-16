"""
Machine 5 - Attacker workstation (client process).

The attacker can reach the controller on the network and can read its
public telemetry (INFO), like someone sniffing the network. It cannot
reach the ML or SPARK units directly. Scenarios:

    replay          resend an already used sequence number
    unauthorized    command from an unauthorized source
    flooding        burst of commands within a few milliseconds
    bad_temp        SET_TEMPERATURE 80 C with a spoofed authorized source
    bad_transition  START while the system is already running
    malformed       bytes that are not a valid JSON message
    all             every scenario, one after the other

Usage: python attacker.py <scenario>
"""

import sys
import time

from common import Logger, send

log = Logger("attacker")
SPOOFED = "authorized_user"


def last_seq():
    return send("attacker", "controller", {"type": "INFO", "client": "attacker"},
                label="INFO (espionnage)")["last_sequence"]


def attack(label, source, seq, command, value=None):
    msg = {"type": "COMMAND", "client": "attacker", "source": source, "seq": seq,
           "command": command, "value": value}
    r = send("attacker", "controller", msg, label=label)
    log(f"   reponse : {r['decision']} ({r['reason']})")
    return r


def replay():
    seq = last_seq()
    log(f"REJEU : renvoi d'une commande capturee avec l'ancien numero de sequence {seq}")
    return [attack(f"REJEU seq {seq}", SPOOFED, seq, "SET_TEMPERATURE", 30.0)]


def unauthorized():
    log("NON AUTORISE : STOP envoye depuis la source 'unauthorized_user'")
    return [attack("STOP (source non autorisee)", "unauthorized_user", last_seq() + 1, "STOP")]


def flooding(count=20):
    log(f"INONDATION : {count} commandes STATUS en rafale")
    seq = last_seq()
    out = []
    for i in range(count):
        out.append(attack(f"INONDATION {i + 1}/{count}", SPOOFED, seq + 1 + i, "STATUS"))
        time.sleep(0.01)
    blocked = sum(r["decision"] == "REJECT" for r in out)
    log(f"INONDATION : {blocked}/{count} commandes bloquees")
    return out


def bad_temp():
    log("TEMPERATURE MANIPULEE : SET_TEMPERATURE 80 C avec une source usurpee")
    return [attack("SET_TEMPERATURE 80", SPOOFED, last_seq() + 1, "SET_TEMPERATURE", 80.0)]


def bad_transition():
    log("TRANSITION INTERDITE : START alors que le systeme tourne deja")
    return [attack("START (deja en marche)", SPOOFED, last_seq() + 1, "START")]


def malformed():
    log("MESSAGE MALFORME : envoi d'octets qui ne sont pas du JSON")
    r = send("attacker", "controller", {}, label="MESSAGE MALFORME", raw=b"{CMD=STOP;;seq=?}\n")
    log(f"   reponse : {r['decision']} ({r['reason']})")
    return [r]


SCENARIOS = {"replay": replay, "unauthorized": unauthorized, "flooding": flooding,
             "bad_temp": bad_temp, "bad_transition": bad_transition, "malformed": malformed}


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "all"
    names = list(SCENARIOS) if name == "all" else [name]
    for n in names:
        SCENARIOS[n]()
        time.sleep(1.5)
