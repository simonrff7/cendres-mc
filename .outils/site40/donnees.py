# -*- coding: utf-8 -*-
"""Les données vivantes du site (site40/donnees/), refaites à chaque relevé. Aucun pseudo n'y est écrit : seulement des nombres.

  python3 donnees.py dispos <fichier.csv> [sortie]    le planning de la semaine : l'onglet publié « planning » de la feuille Google
                                                      (Date, Moment, Joueurs : déjà compté), ou toutes les réponses exportées en CSV
  python3 donnees.py etat [sortie] [--carte AAAA-MM-JJTHH:MM]
                                                      le nombre de joueurs : fichier site/etat.json du plugin s'il existe
                                                      (joueurs par jeu), sinon la commande « list » (total seulement)

Règle du planning : une réponse vaut pour les 7 jours qui suivent son envoi. Chaque case cochée (« Samedi soir ») compte pour
le prochain samedi soir à venir. Si un joueur répond plusieurs fois, seule sa dernière réponse avec des dispos compte."""
import csv
import datetime as dt
import json
import os
import re
import subprocess
import sys
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(ICI, '..', '..', 'site40', 'donnees')
PARIS = ZoneInfo('Europe/Paris')
JOURS = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche']
HEURE = {'aprem': (14, 0), 'soir': (20, 30)}


def creneau(texte):
    """« Samedi après-midi (14 h) » -> (5, 'aprem')."""
    t = texte.strip().lower()
    for i, j in enumerate(JOURS):
        if t.startswith(j):
            return i, ('aprem' if 'après-midi' in t or 'apres-midi' in t else 'soir')
    return None


def est_publie(tete):
    """Vrai si la première ligne est celle de l'onglet publié (et pas une page d'erreur de Google)."""
    return [t.strip().lower() for t in tete[:3]] == ['date', 'moment', 'joueurs']


def compte_publie(lignes):
    """L'onglet publié : la feuille a déjà compté, on ne garde que ce qui a la bonne forme."""
    compte = {}
    for l in lignes:
        if len(l) < 3 or not re.fullmatch(r'\d{4}-\d\d-\d\d', l[0].strip()) or not l[2].strip().isdigit():
            continue
        moment = {'après-midi': 'aprem', 'soir': 'soir'}.get(l[1].strip().lower())
        if moment and int(l[2]) > 0:
            compte[(l[0].strip(), moment)] = min(int(l[2]), 99)
    return compte


def compte_reponses(tete, lignes):
    """Toutes les réponses du formulaire. La formule de l'onglet « planning » (PLANNING.md) fait exactement ce compte."""
    col = lambda mot: next(i for i, t in enumerate(tete) if mot in t.lower())
    c_quand, c_pseudo, c_dispo = col('horodateur'), col('pseudo minecraft'), col('dispo')
    derniere = {}
    for l in lignes:
        if len(l) <= c_dispo or not l[c_dispo].strip():
            continue
        try:
            quand = dt.datetime.strptime(l[c_quand].strip(), '%d/%m/%Y %H:%M:%S').replace(tzinfo=PARIS)
        except ValueError:
            continue
        pseudo = l[c_pseudo].strip().lower()
        if not pseudo or 'test' in pseudo and 'ignorer' in pseudo:
            continue
        if pseudo not in derniere or quand > derniere[pseudo][0]:
            derniere[pseudo] = (quand, l[c_dispo])
    compte = {}
    for quand, texte in derniere.values():
        for morceau in re.split(r',\s*(?=[A-Za-zÀ-ÿ])', texte):
            c = creneau(morceau)
            if not c:
                continue
            jour, moment = c
            for k in range(8):
                d = (quand + dt.timedelta(days=k)).date()
                if d.weekday() != jour:
                    continue
                debut = dt.datetime(d.year, d.month, d.day, *HEURE[moment], tzinfo=PARIS)
                if debut + dt.timedelta(hours=3) < quand:      # déjà passé au moment de répondre
                    continue
                if debut - quand > dt.timedelta(days=7, hours=12):
                    break
                compte[(d.isoformat(), moment)] = compte.get((d.isoformat(), moment), 0) + 1
                break
    return compte


def dispos(chemin_csv, sortie=SORTIE, maintenant=None):
    maintenant = maintenant or dt.datetime.now(PARIS)
    lignes = list(csv.reader(open(chemin_csv, encoding='utf-8-sig')))
    tete, lignes = lignes[0], lignes[1:]
    compte = compte_publie(lignes) if est_publie(tete) else compte_reponses(tete, lignes)
    auj = maintenant.date()
    semaine = {(auj + dt.timedelta(days=i)).isoformat() for i in range(7)}
    creneaux = [{'date': d, 'moment': m, 'n': n} for (d, m), n in sorted(compte.items()) if d in semaine]
    os.makedirs(sortie, exist_ok=True)
    out = {'maj': maintenant.isoformat(timespec='seconds'), 'creneaux': creneaux}
    json.dump(out, open(os.path.join(sortie, 'dispos.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    return out


def oh(outil, args):
    r = subprocess.run(['bash', os.path.join(ICI, '..', 'oneheberge', 'oh.sh'), outil, json.dumps(args)], capture_output=True, text=True, timeout=150)
    return r.returncode, r.stdout


def etat(sortie=SORTIE, carte=None):
    maintenant = dt.datetime.now(PARIS)
    out = {'maj': maintenant.isoformat(timespec='seconds')}
    code, txt = oh('get_server', {})
    en_ligne = code == 0 and '"status": "running"' in txt
    out['en_ligne'] = en_ligne
    if en_ligne:
        # 1) le relevé du plugin (joueurs par jeu), écrit chaque minute par le serveur
        code, txt = oh('read_file', {'file': '/plugins/HungerGamesKits/site/etat.json'})
        try:
            m = re.search(r'\{.*\}', txt, re.S)
            p = json.loads(m.group(0)) if code == 0 and m else None
            if isinstance(p, dict) and isinstance(p.get('content'), str):   # réponse de l'API : {"content": "<le fichier>"}
                p = json.loads(p['content'])
        except ValueError:
            p = None
        if p and p.get('t') and abs(maintenant.timestamp() - float(p['t'])) > 600:
            p = None   # relevé du plugin trop vieux (plus de 10 min) : on se rabat sur « list »
        if p and isinstance(p.get('modes'), dict):
            out['total'] = int(p.get('total', 0))
            out['modes'] = {k: int(v) for k, v in p['modes'].items() if k in ('ash', 'brez', 'survie', 'iles', 'mini', 'hall')}
        else:
            # 2) sinon le total, par la commande « list »
            oh('send_command', {'command': 'list'})
            import time; time.sleep(2)
            code, txt = oh('get_logs', {})
            trouve = re.findall(r'There are (\d+) of a max of (\d+) players online', txt)
            if trouve:
                out['total'] = int(trouve[-1][0])
    if carte:
        out['carte'] = {'maj': carte, 'v': re.sub(r'\D', '', carte)[:12]}
    else:
        ancien = os.path.join(sortie, 'etat.json')
        try:
            vieux = json.load(open(ancien))
            if 'carte' in vieux: out['carte'] = vieux['carte']
        except (OSError, ValueError):
            pass
    os.makedirs(sortie, exist_ok=True)
    json.dump(out, open(os.path.join(sortie, 'etat.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    return out


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == 'dispos':
        print(json.dumps(dispos(a[1], a[2] if len(a) > 2 else SORTIE), ensure_ascii=False))
    elif a and a[0] == 'etat':
        carte = a[a.index('--carte') + 1] if '--carte' in a else None
        rest = [x for x in a[1:] if x != '--carte' and x != carte]
        print(json.dumps(etat(rest[0] if rest else SORTIE, carte), ensure_ascii=False))
    else:
        print(__doc__)
