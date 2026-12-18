# -*- coding: utf-8 -*-
"""Les relevés du plugin (3.14) : le dessus des morceaux de la survie changés par les joueurs.

Le plugin écrit plugins/HungerGamesKits/site/carte/r.X.Z.txt sur le serveur, une ligne par morceau de 16 × 16 blocs :
« cx cz t noms base64 ». noms = les noms de blocs et de biomes du morceau, séparés par des virgules (indice 1 = le
premier, 0 = rien). base64 = zlib de : 256 hauteurs (2 octets, -32768 = rien), puis 256 octets pour chacun de bloc,
eau (profondeur), fond (sous l'eau), biome, fleur. Colonne i = z * 16 + x. Les mêmes champs que region.py.

poser(res, texte, rx, rz) recouvre les colonnes d'une région (dictionnaire de region.py, chargé d'un .npz) avec les
relevés du texte ; les colonnes d'origine ne changent pas sur le disque.
Usage pour vérifier un fichier : python3 releves.py r.4.4.txt"""
import base64
import sys
import zlib

import numpy as np

CHAMPS = ('bloc', 'eau', 'fond', 'biome', 'fleur')


def lire(texte):
    """Les morceaux d'un fichier : liste de (cx, cz, t, noms, colonnes) ; colonnes = dict de tableaux 16 × 16."""
    out = []
    for l in texte.splitlines():
        if not l or l.startswith('#'): continue
        p = l.split(' ')
        if len(p) != 5: continue
        cx, cz, t = int(p[0]), int(p[1]), int(p[2])
        noms = p[3].split(',') if p[3] else []
        b = zlib.decompress(base64.b64decode(p[4]))
        if len(b) != 512 + 256 * 5: continue
        col = {'haut': np.frombuffer(b[:512], '>i2').astype(np.int16).reshape(16, 16)}
        for k, c in enumerate(CHAMPS):
            col[c] = np.frombuffer(b[512 + 256 * k:768 + 256 * k], np.uint8).reshape(16, 16)
        out.append((cx, cz, t, noms, col))
    return out


def poser(res, texte, rx, rz):
    """Recouvre la région (rx, rz) de res (noms, haut, bloc, eau, fond, biome, fleur) ; rend le nombre de morceaux posés."""
    noms = [str(n) for n in res['noms']]
    ids = {n: i for i, n in enumerate(noms)}

    def nid(n):
        if n not in ids:
            ids[n] = len(noms); noms.append(n)
        return ids[n]

    n = 0
    for cx, cz, t, nm, col in lire(texte):
        if cx >> 5 != rx or cz >> 5 != rz: continue
        x0, z0 = (cx & 31) * 16, (cz & 31) * 16
        # indice local (1 = premier nom) -> indice dans la région ; 0 -> 0 (rien)
        table = np.zeros(256, np.int64)
        for k, nom in enumerate(nm):
            table[k + 1] = nid(nom)
        sl = (slice(z0, z0 + 16), slice(x0, x0 + 16))
        res['haut'][sl] = col['haut']
        for c in ('eau',):
            res[c][sl] = col[c]
        for c in ('bloc', 'fond', 'biome', 'fleur'):
            res[c][sl] = table[col[c]]
        n += 1
    res['noms'] = noms
    return n


if __name__ == '__main__':
    for f in sys.argv[1:]:
        with open(f, encoding='utf-8') as fh:
            m = lire(fh.read())
        hauts = [int(c['haut'][c['haut'] > -32768].max()) for _, _, _, _, c in m if (c['haut'] > -32768).any()]
        print(f, len(m), 'morceaux', 'plus haut', max(hauts) if hauts else '-', 'dernier', max((t for _, _, t, _, _ in m), default=0))
