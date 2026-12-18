# -*- coding: utf-8 -*-
"""Dessine la carte de la survie à partir des colonnes (region.py) : une image de 4096 × 4096 (1 pixel = 1 bloc),
avec le relief éclairé du nord-ouest et l'eau plus sombre quand elle est profonde, puis la découpe en tuiles.

Usage : python3 dessiner.py <dossier colonnes> <dossier tuiles> [--apercu fichier.jpg] [--regions r.3.3,r.4.4] [--releves dossier]
Tuiles : <z>/<x>_<y>.webp, 512 px, z = 0 (toute la carte en 512 px) à 3 (1 bloc = 1 pixel).
Avec --regions, seules les tuiles qui touchent ces régions sont refaites (et leurs parents).
Avec --releves, les morceaux relevés par le plugin (r.X.Z.txt, voir releves.py) recouvrent la carte d'origine."""
import os
import sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from couleurs import couleur  # noqa: E402
from releves import poser  # noqa: E402

N_REG = 8            # 8 × 8 régions de 512 blocs : Utoropos fait 4096 × 4096 (0 à 4095)
TAILLE = 512 * N_REG
TUILE = 512
ZMAX = 3


def charger(dossier, releves=None):
    H = np.full((TAILLE, TAILLE), -32768, np.int16)
    C = np.zeros((TAILLE, TAILLE, 3), np.float32)
    E = np.zeros((TAILLE, TAILLE), np.int16)
    for rx in range(N_REG):
        for rz in range(N_REG):
            p = os.path.join(dossier, 'r.%d.%d.npz' % (rx, rz))
            if not os.path.exists(p): continue
            d = dict(np.load(p))
            r = os.path.join(releves, 'r.%d.%d.txt' % (rx, rz)) if releves else None
            if r and os.path.exists(r):
                with open(r, encoding='utf-8') as fh:
                    poser(d, fh.read(), rx, rz)
            noms = [str(n) for n in d['noms']]
            haut, bloc, eau, fond, bio, fleur = d['haut'], d['bloc'], d['eau'], d['fond'], d['biome'], d['fleur']
            sl = (slice(rz * 512, rz * 512 + 512), slice(rx * 512, rx * 512 + 512))
            H[sl] = haut; E[sl] = eau
            # une couleur par paire (bloc, biome)
            cle = bloc.astype(np.int64) * 65536 + bio
            uniq, inv = np.unique(cle, return_inverse=True)
            pal = np.array([couleur(noms[u // 65536], noms[u % 65536]) for u in uniq], np.float32)
            col = pal[inv.reshape(bloc.shape)]
            # sous l'eau peu profonde : on devine le fond
            m = (eau > 0) & (fond > 0)
            if m.any():
                cf = fond.astype(np.int64) * 65536 + bio
                uf, invf = np.unique(cf[m], return_inverse=True)
                palf = np.array([couleur(noms[u // 65536], noms[u % 65536]) for u in uf], np.float32)
                cfond = palf[invf]
                prof = eau[m].astype(np.float32)
                a = np.clip(0.55 - prof * 0.09, 0, 0.55)[:, None]
                col[m] = col[m] * (1 - a) + cfond * a
            # quelques fleurs sur l'herbe
            mf = fleur > 0
            if mf.any():
                uf = np.unique(fleur[mf])
                for u in uf:
                    mm = fleur == u
                    col[mm] = col[mm] * 0.6 + couleur(noms[u], 'plains') * 0.4
            C[sl] = col
    return H, C, E


def ombrer(H, C, E):
    h = H.astype(np.float32)
    vide = H == -32768
    h[vide] = 62
    # relief : lumière du nord-ouest
    gx = np.zeros_like(h); gz = np.zeros_like(h)
    gx[:, 1:-1] = (h[:, 2:] - h[:, :-2]) / 2
    gz[1:-1, :] = (h[2:, :] - h[:-2, :]) / 2
    terre = E == 0
    gx[~terre] = 0; gz[~terre] = 0
    k = 1.6
    nx, nz, ny = -gx * k, -gz * k, np.ones_like(h)
    ln = np.sqrt(nx * nx + nz * nz + ny * ny)
    lx, ly, lz = -0.55, 0.75, -0.55
    ll = (lx * lx + ly * ly + lz * lz) ** 0.5
    lam = (nx * lx + ny * ly + nz * lz) / ln / ll
    flat = ly / ll
    om = 1.0 + (lam - flat) * 1.15
    # marche de bloc (comme les cartes du jeu) : plus clair si plus haut que le voisin du nord
    d = np.zeros_like(h); d[1:, :] = h[1:, :] - h[:-1, :]
    om += np.clip(d, -2, 2) * 0.035 * terre
    # altitude : un peu plus lumineux en haut
    om *= 0.94 + np.clip((h - 62) / 160, -0.1, 0.25) * 0.5 * terre + 0.06 * ~terre
    # eau : plus sombre en profondeur
    p = E.astype(np.float32)
    om_eau = 1.0 - np.clip(p / 28, 0, 1) * 0.42
    om = np.where(terre, om, om_eau)
    out = C * om[..., None]
    out[vide] = (14, 12, 11)
    # léger étalonnage : contraste et chaleur
    out = (out - 128) * 1.06 + 128
    out[..., 0] *= 1.03; out[..., 2] *= 0.97
    return np.clip(out, 0, 255).astype(np.uint8)


def decouper(img, regions=None):
    """Les tuiles (« z/x_y.webp », image PIL) ; regions = liste de (rx, rz) : seulement celles qui les touchent."""
    pil = Image.fromarray(img)
    for z in range(ZMAX, -1, -1):
        echelle = 2 ** (ZMAX - z)              # blocs par pixel
        n = TAILLE // echelle // TUILE
        cote = TUILE * echelle
        im = pil if echelle == 1 else pil.resize((TAILLE // echelle, TAILLE // echelle), Image.Resampling.BOX)
        for tx in range(n):
            for ty in range(n):
                if regions is not None:
                    x0, z0 = tx * cote, ty * cote
                    if not any(x0 <= rx * 512 < x0 + cote and z0 <= rz * 512 < z0 + cote for rx, rz in regions): continue
                yield '%d/%d_%d.webp' % (z, tx, ty), im.crop((tx * TUILE, ty * TUILE, tx * TUILE + TUILE, ty * TUILE + TUILE))


def enregistrer(t, f):
    """Une tuile en WebP : sans perte au zoom le plus fort, qualité 92 au-dessous."""
    os.makedirs(os.path.dirname(f), exist_ok=True)
    if f.replace(os.sep, '/').split('/')[-2] == str(ZMAX):
        t.save(f, 'WEBP', lossless=True, quality=100, method=4)
    else:
        t.save(f, 'WEBP', quality=92, method=4)


def tuiles(img, sortie, regions=None):
    """Écrit les tuiles ; regions = liste de (rx, rz) à refaire, ou None pour tout."""
    faites = []
    for rel, t in decouper(img, regions):
        enregistrer(t, os.path.join(sortie, rel))
        faites.append(rel)
    return faites


if __name__ == '__main__':
    col, sortie = sys.argv[1], sys.argv[2]
    args = sys.argv[3:]
    apercu = args[args.index('--apercu') + 1] if '--apercu' in args else None
    regions = None
    if '--regions' in args:
        regions = [tuple(int(v) for v in r.split('.')[1:3]) for r in args[args.index('--regions') + 1].split(',') if r]
    H, C, E = charger(col, args[args.index('--releves') + 1] if '--releves' in args else None)
    img = ombrer(H, C, E)
    if apercu:
        Image.fromarray(img).save(apercu.replace('.jpg', '-plein.png'))
        Image.fromarray(img).resize((1024, 1024), Image.Resampling.LANCZOS).save(apercu, quality=88)
    f = tuiles(img, sortie, regions)
    print('TUILES', len(f))
