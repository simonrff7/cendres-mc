# -*- coding: utf-8 -*-
"""Mise à jour horaire du site « Cendres MC » (sans toucher à la page) : prépare les fichiers à republier en mode patch.

  python3 -I tools/site40/maj.py [--csv réponses.csv] [--sortie /home/user/site-maj] [--sans-carte]
  python3 -I tools/site40/maj.py --publie      (après un publish_files réussi : note les tuiles comme publiées)
  python3 -I tools/site40/maj.py --publie origine   (une fois : le site montre la carte d'origine)

1. Carte de la survie : relit sur le serveur plugins/HungerGamesKits/site/carte/r.X.Z.txt (plugin 3.14 et plus), garde ceux
   qui ont changé dans /mnt/project-files/site-carte/releves/, redessine les tuiles des régions touchées (carte d'origine
   /mnt/project-files/site-carte/colonnes/ + relevés) : toute tuile dont les pixels diffèrent de la dernière publication
   notée (releves/publie.json) est écrite dans la sortie. Tant que « --publie » n'a pas confirmé, elles sont refaites.
2. Planning : refait donnees/dispos.json. Sans Claude, il lit l'onglet publié de la feuille des réponses (planning.json : une
   date, un moment, un nombre de joueurs, rien d'autre) ; --csv donne un fichier à la place. Pas lu : l'ancien planning reste.
3. Joueurs : refait donnees/etat.json (site/etat.json du plugin, sinon « list »).

Dernière ligne : MAJ_OK <json> avec la liste des fichiers à publier ({"as": chemin sur le site, "path": fichier local}),
ou MAJ_ECHEC <raison>. Aucun pseudo n'est écrit : seulement des nombres et la carte."""
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sys
import time
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, 'carte'))
import donnees  # noqa: E402

# Dossier d'état de la carte (colonnes d'origine, relevés, suivi.json, publie.json). Par défaut le dossier partagé du projet ;
# la GitHub Action et pages.py passent le dossier .etat-carte du dépôt du site (SITE_CARTE_DIR).
PERSO = os.environ.get('SITE_CARTE_DIR') or '/mnt/project-files/site-carte'
SERVEUR = 'plugins/HungerGamesKits/site/carte'


def json_de(txt):
    m = re.search(r'\{.*\}', txt, re.S)
    return json.loads(m.group(0)) if m else None


def carte(sortie, journal):
    """Rend (fichiers, maj_carte) ; maj_carte = la date du dernier dessin (ISO) ou None."""
    suivi_f = os.path.join(PERSO, 'releves', 'suivi.json')
    try:
        suivi = json.load(open(suivi_f, encoding='utf-8'))
    except (OSError, ValueError):
        suivi = {'fichiers': {}, 'carte': None}
    code, txt = donnees.oh('list_files', {'directory': '/' + SERVEUR})
    liste = json_de(txt) if code == 0 else None
    if not liste or 'files' not in liste:
        journal.append('carte : pas de relevés sur le serveur (plugin d\'avant la 3.14 ou dossier vide)')
        return [], suivi.get('carte')
    changes = []
    for f in liste['files']:
        nom = f.get('name', '')
        if not re.fullmatch(r'r\.-?\d+\.-?\d+\.txt', nom) or not f.get('file', True):
            continue
        if suivi['fichiers'].get(nom) == f.get('modified'):
            continue
        code, txt = donnees.oh('read_file', {'file': '/' + SERVEUR + '/' + nom})
        d = json_de(txt) if code == 0 else None
        contenu = d.get('content') if d else None
        if contenu is None:
            journal.append('carte : lecture impossible de ' + nom)
            continue
        from releves import lire
        n = len(lire(contenu))
        os.makedirs(os.path.join(PERSO, 'releves'), exist_ok=True)
        with open(os.path.join(PERSO, 'releves', nom), 'w', encoding='utf-8') as fh:
            fh.write(contenu)
        suivi['fichiers'][nom] = f.get('modified')
        rx, rz = int(nom.split('.')[1]), int(nom.split('.')[2])
        if 0 <= rx < 8 and 0 <= rz < 8:
            changes.append((rx, rz))
        journal.append('carte : %s, %d morceau(x)' % (nom, n))
    fichiers = []
    if changes:
        suivi['carte'] = dt.datetime.now(donnees.PARIS).isoformat(timespec='minutes')
        suivi['a_publier'] = True
    if suivi.get('a_publier'):
        # Le dossier partagé recompresse les images qu'on y écrit : on compare donc les tuiles par leurs pixels
        # (empreinte de l'image avant compression), et on publie les fichiers faits ici, jamais ceux du dossier partagé.
        import dessiner
        H, C, E = dessiner.charger(os.path.join(PERSO, 'colonnes'), os.path.join(PERSO, 'releves'))
        img = dessiner.ombrer(H, C, E)
        publie = lire_publie()
        attente = {}
        for rel, t in dessiner.decouper(img):
            h = hashlib.sha256(t.tobytes()).hexdigest()
            if publie.get(rel) == h:
                continue
            dst = os.path.join(sortie, 'carte', rel)
            dessiner.enregistrer(t, dst)
            fichiers.append({'as': 'carte/' + rel, 'path': dst})
            attente[rel] = h
        suivi['en_attente'] = attente
        suivi['a_publier'] = bool(attente)
        journal.append('carte : %d tuile(s) à publier%s' % (len(attente), ' (%d région(s) changée(s))' % len(changes) if changes else ''))
    os.makedirs(os.path.dirname(suivi_f), exist_ok=True)
    with open(suivi_f + '.tmp', 'w', encoding='utf-8') as fh:
        json.dump(suivi, fh, ensure_ascii=False, indent=1)
    os.replace(suivi_f + '.tmp', suivi_f)
    return fichiers, suivi.get('carte')


def empreintes_dessin(dossier_colonnes, releves=None):
    """{ « z/x_y.webp » : empreinte des pixels } de la carte dessinée (avant compression)."""
    import dessiner
    H, C, E = dessiner.charger(dossier_colonnes, releves)
    img = dessiner.ombrer(H, C, E)
    return {rel: hashlib.sha256(t.tobytes()).hexdigest() for rel, t in dessiner.decouper(img)}


def lire_publie():
    try:
        return json.load(open(os.path.join(PERSO, 'releves', 'publie.json'), encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def ecrire_json(f, d):
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f + '.tmp', 'w', encoding='utf-8') as fh:
        json.dump(d, fh, ensure_ascii=False, indent=0)
    os.replace(f + '.tmp', f)


def noter_publie(origine=False):
    """Après une publication réussie : les tuiles en attente sont celles du site.
    --publie origine : le site montre la carte d'origine (sans relevés) : on repart de là."""
    f = os.path.join(PERSO, 'releves', 'publie.json')
    sf = os.path.join(PERSO, 'releves', 'suivi.json')
    try:
        suivi = json.load(open(sf, encoding='utf-8'))
    except (OSError, ValueError):
        suivi = {'fichiers': {}, 'carte': None}
    if origine:
        publie = empreintes_dessin(os.path.join(PERSO, 'colonnes'))
    else:
        publie = lire_publie()
        publie.update(suivi.get('en_attente') or {})
    ecrire_json(f, publie)
    suivi['en_attente'] = {}
    suivi['a_publier'] = False if not origine else True
    ecrire_json(sf, suivi)
    print('PUBLIE_OK %d tuile(s) notée(s)' % len(publie))


def planning_publie(dossier, journal):
    """L'onglet « planning » de la feuille des réponses, téléchargé en CSV ; None s'il n'est pas branché ou pas lisible (jamais une erreur)."""
    try:
        adresse = json.load(open(os.path.join(ICI, 'planning.json'), encoding='utf-8')).get('csv')
    except (OSError, ValueError):
        adresse = None
    if not adresse:
        return None
    pourquoi = ''
    for essai in range(3):
        try:
            texte = urllib.request.urlopen(urllib.request.Request(adresse, headers={'User-Agent': 'planning/1'}), timeout=30).read().decode('utf-8-sig')
            if donnees.est_publie(texte.split('\n', 1)[0].split(',')):     # Google rend parfois une page d'excuses au lieu du fichier
                f = os.path.join(dossier, 'planning.csv')
                open(f, 'w', encoding='utf-8').write(texte)
                return f
            pourquoi = 'réponse inattendue'
        except Exception as e:  # le planning ne doit jamais empêcher le reste
            pourquoi = repr(e)[:120]
        time.sleep(4 * (essai + 1))
    journal.append('planning : pas lu (%s), l\'ancien reste' % pourquoi)
    return None


def main(a):
    sortie = a[a.index('--sortie') + 1] if '--sortie' in a else '/home/user/site-maj'
    csv = a[a.index('--csv') + 1] if '--csv' in a else None
    if os.path.isdir(sortie):
        shutil.rmtree(sortie)
    os.makedirs(os.path.join(sortie, 'donnees'))
    journal, fichiers = [], []
    maj_carte = None
    if '--sans-carte' not in a:
        try:
            f, maj_carte = carte(sortie, journal)
            fichiers += f
        except Exception as e:  # la carte ne doit jamais empêcher le reste
            journal.append('carte : erreur ' + repr(e))
            try:
                maj_carte = json.load(open(os.path.join(PERSO, 'releves', 'suivi.json'))).get('carte')
            except (OSError, ValueError):
                pass
    else:  # la carte est faite ailleurs (l'Action du dépôt du site) : on garde seulement sa date pour etat.json
        try:
            maj_carte = json.load(open(os.path.join(PERSO, 'releves', 'suivi.json'), encoding='utf-8')).get('carte')
        except (OSError, ValueError):
            pass
    csv = csv or planning_publie(sortie, journal)
    if csv:
        d = donnees.dispos(csv, os.path.join(sortie, 'donnees'))
        fichiers.append({'as': 'donnees/dispos.json', 'path': os.path.join(sortie, 'donnees', 'dispos.json')})
        journal.append('planning : %d créneau(x) avec du monde' % len(d['creneaux']))
    e = donnees.etat(os.path.join(sortie, 'donnees'), maj_carte)
    fichiers.append({'as': 'donnees/etat.json', 'path': os.path.join(sortie, 'donnees', 'etat.json')})
    journal.append('joueurs : %s, total %s, %s' % ('en ligne' if e.get('en_ligne') else 'serveur arrêté', e.get('total', '?'), json.dumps(e.get('modes', {}))))
    for l in journal:
        print(l)
    print('MAJ_OK ' + json.dumps({'fichiers': fichiers}, ensure_ascii=False))


if __name__ == '__main__':
    try:
        if '--publie' in sys.argv:
            noter_publie('origine' in sys.argv)
            sys.exit(0)
        main(sys.argv[1:])
    except Exception as e:
        print('MAJ_ECHEC ' + repr(e))
        sys.exit(1)
