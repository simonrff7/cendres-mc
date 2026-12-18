# -*- coding: utf-8 -*-
"""Couleur vue d'en haut de chaque bloc : moyenne de sa texture officielle (client 26.3), teintée par le biome
comme dans le jeu (herbe, feuilles, eau). MC_TEX = dossier des textures extraites (block/...)."""
import os
from functools import lru_cache
import numpy as np
from PIL import Image

TEX = os.environ.get('MC_TEX', '/home/user/mc/tex')
# Sans les textures du jeu (nouvelle machine) : les moyennes déjà calculées, gardées dans le dépôt.
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'textures-moyennes.json')
_CACHE = None


def _cache():
    global _CACHE
    if _CACHE is None:
        import json
        _CACHE = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    return _CACHE

# température et humidité des biomes (valeurs du jeu), pour la teinte de l'herbe et des feuilles
CLIMAT = {
    'plains': (0.8, 0.4), 'sunflower_plains': (0.8, 0.4), 'forest': (0.7, 0.8), 'flower_forest': (0.7, 0.8),
    'birch_forest': (0.6, 0.6), 'old_growth_birch_forest': (0.6, 0.6), 'dark_forest': (0.7, 0.8), 'taiga': (0.25, 0.8),
    'snowy_taiga': (-0.5, 0.4), 'old_growth_pine_taiga': (0.3, 0.8), 'old_growth_spruce_taiga': (0.25, 0.8),
    'jungle': (0.95, 0.9), 'sparse_jungle': (0.95, 0.8), 'bamboo_jungle': (0.95, 0.9), 'savanna': (2.0, 0.0),
    'savanna_plateau': (2.0, 0.0), 'windswept_savanna': (2.0, 0.0), 'desert': (2.0, 0.0), 'badlands': (2.0, 0.0),
    'wooded_badlands': (2.0, 0.0), 'eroded_badlands': (2.0, 0.0), 'swamp': (0.8, 0.9), 'mangrove_swamp': (0.8, 0.9),
    'meadow': (0.5, 0.8), 'cherry_grove': (0.5, 0.8), 'grove': (-0.2, 0.8), 'snowy_slopes': (-0.3, 0.9),
    'frozen_peaks': (-0.7, 0.9), 'jagged_peaks': (-0.7, 0.9), 'stony_peaks': (1.0, 0.3), 'windswept_hills': (0.2, 0.3),
    'windswept_forest': (0.2, 0.3), 'windswept_gravelly_hills': (0.2, 0.3), 'snowy_plains': (0.0, 0.5),
    'ice_spikes': (0.0, 0.5), 'beach': (0.8, 0.4), 'snowy_beach': (0.05, 0.3), 'stony_shore': (0.2, 0.3),
    'river': (0.5, 0.5), 'frozen_river': (0.0, 0.5), 'ocean': (0.5, 0.5), 'deep_ocean': (0.5, 0.5),
    'warm_ocean': (0.5, 0.5), 'lukewarm_ocean': (0.5, 0.5), 'deep_lukewarm_ocean': (0.5, 0.5), 'cold_ocean': (0.5, 0.5),
    'deep_cold_ocean': (0.5, 0.5), 'frozen_ocean': (0.0, 0.5), 'deep_frozen_ocean': (0.5, 0.5),
    'mushroom_fields': (0.9, 1.0), 'dripstone_caves': (0.8, 0.4), 'lush_caves': (0.5, 0.5), 'pale_garden': (0.7, 0.8),
}
HERBE_FIXE = {'badlands': 0x90814D, 'wooded_badlands': 0x90814D, 'eroded_badlands': 0x90814D, 'swamp': 0x6A7039,
              'mangrove_swamp': 0x6A7039, 'pale_garden': 0x778272}
FEUILLE_FIXE = {'badlands': 0x9E814D, 'wooded_badlands': 0x9E814D, 'eroded_badlands': 0x9E814D, 'swamp': 0x6A7039,
                'mangrove_swamp': 0x8DB127, 'pale_garden': 0x878D76}
EAU = {'warm_ocean': 0x43D5EE, 'lukewarm_ocean': 0x45ADF2, 'deep_lukewarm_ocean': 0x45ADF2, 'cold_ocean': 0x3D57D6,
       'deep_cold_ocean': 0x3D57D6, 'frozen_ocean': 0x3938C9, 'deep_frozen_ocean': 0x3938C9, 'frozen_river': 0x3938C9,
       'swamp': 0x617B64, 'mangrove_swamp': 0x3A7A6A, 'snowy_plains': 0x3938C9, 'snowy_taiga': 0x3938C9}
FEUILLES_SANS_TEINTE = {'cherry_leaves', 'azalea_leaves', 'flowering_azalea_leaves', 'pale_oak_leaves'}
FEUILLES_FIXES = {'birch_leaves': 0x80A755, 'spruce_leaves': 0x619961}


def rgb(h):
    return np.array([(h >> 16) & 255, (h >> 8) & 255, h & 255], np.float32)


@lru_cache(None)
def _carte(nom):
    if not os.path.isdir(TEX):
        return None
    return np.asarray(Image.open(os.path.join(TEX, 'colormap', nom + '.png')).convert('RGB'), np.float32) if os.path.exists(os.path.join(TEX, 'colormap', nom + '.png')) else None


def teinte(biome, quoi):
    if quoi == 'eau': return rgb(EAU.get(biome, 0x3F76E4))
    if not os.path.isdir(TEX) and (quoi + ':' + biome) in _cache():
        return np.array(_cache()[quoi + ':' + biome], np.float32)
    fixe = (HERBE_FIXE if quoi == 'herbe' else FEUILLE_FIXE).get(biome)
    if fixe is not None: return rgb(fixe)
    t, d = CLIMAT.get(biome, (0.8, 0.4))
    t = min(max(t, 0.0), 1.0); d = min(max(d, 0.0), 1.0) * t
    cm = _carte('grass' if quoi == 'herbe' else 'foliage')
    if cm is None: return rgb(0x7CBD6B if quoi == 'herbe' else 0x59AE30)
    c = cm[int((1 - d) * 255), int((1 - t) * 255)]
    if biome == 'dark_forest' and quoi == 'herbe':
        h = (int(c[0]) << 16) | (int(c[1]) << 8) | int(c[2])
        c = rgb(((h & 0xFEFEFE) + 0x28340A) >> 1)
    return c


@lru_cache(None)
def moyenne(fichier):
    if not os.path.isdir(TEX):
        v = _cache().get(fichier)
        return None if v is None else np.array(v, np.float32)
    p = os.path.join(TEX, 'block', fichier + '.png')
    if not os.path.exists(p): return None
    a = np.asarray(Image.open(p).convert('RGBA'), np.float32)
    a = a[:a.shape[1]] if a.shape[0] > a.shape[1] else a   # textures animées : première image
    w = a[..., 3:4] / 255.0
    if w.sum() < 1: return None
    return (a[..., :3] * w).sum((0, 1)) / w.sum()


BOIS = ['oak', 'spruce', 'birch', 'jungle', 'acacia', 'dark_oak', 'mangrove', 'cherry', 'bamboo', 'crimson', 'warped', 'pale_oak']
SECOURS = {'chest': 0xA0702E, 'trapped_chest': 0xA0702E, 'ender_chest': 0x1E3A38, 'bell': 0xD9A933, 'lantern': 0xE6A43C,
           'soul_lantern': 0x5ED3D6, 'campfire': 0xD96A1E, 'soul_campfire': 0x3FB8C0, 'fire': 0xE8762A, 'lava': 0xD55A12,
           'conduit': 0xA08458, 'decorated_pot': 0x9A5A3C, 'flower_pot': 0x7A4130, 'player_head': 0x6B4A33,
           'skeleton_skull': 0xC8C8C8, 'banner': 0xD8D8D8, 'sign': 0xA0824C, 'hanging_sign': 0xA0824C, 'bed': 0xB33A3A,
           'shulker_box': 0x8E6A8E, 'end_portal_frame': 0x5B7A62, 'water': 0x3F76E4, 'cobweb': 0xDDDDDD, 'scaffolding': 0xC9A25E,
           'iron_chain': 0x3A3F4A, 'chain': 0x3A3F4A, 'lectern': 0xA0824C, 'enchanting_table': 0x8A2E34, 'brewing_stand': 0x7A6A55,
           'anvil': 0x444444, 'grindstone': 0x8A8A8A, 'cauldron': 0x3A3A3A, 'water_cauldron': 0x3F76E4, 'hopper': 0x3F3F3F}


def fichier_de(nom):
    """Nom de la texture du dessus d'un bloc (devine depuis son nom)."""
    special = {'grass_block': 'grass_block_top', 'water': 'water_still', 'lava': 'lava_still', 'snow': 'snow',
               'dirt_path': 'dirt_path_top', 'podzol': 'podzol_top', 'mycelium': 'mycelium_top', 'farmland': 'farmland_moist',
               'moss_carpet': 'moss_block', 'pale_moss_carpet': 'pale_moss_block', 'bamboo': 'bamboo_stalk', 'magma_block': 'magma',
               'smooth_stone_slab': 'smooth_stone', 'petrified_oak_slab': 'oak_planks', 'smooth_quartz': 'quartz_block_bottom',
               'quartz_block': 'quartz_block_top', 'sandstone': 'sandstone_top', 'red_sandstone': 'red_sandstone_top',
               'smooth_sandstone': 'sandstone_top', 'smooth_red_sandstone': 'red_sandstone_top', 'cut_sandstone': 'sandstone_top',
               'melon': 'melon_top', 'pumpkin': 'pumpkin_top', 'carved_pumpkin': 'pumpkin_top', 'jack_o_lantern': 'pumpkin_top',
               'hay_block': 'hay_block_top', 'tnt': 'tnt_top', 'crafting_table': 'crafting_table_top', 'furnace': 'furnace_top',
               'blast_furnace': 'blast_furnace_top', 'smoker': 'smoker_top', 'barrel': 'barrel_top', 'composter': 'composter_top',
               'bookshelf': 'oak_planks', 'chiseled_bookshelf': 'chiseled_bookshelf_top', 'cactus': 'cactus_top', 'snow_block': 'snow',
               'powder_snow': 'powder_snow', 'dried_kelp_block': 'dried_kelp_top', 'bone_block': 'bone_block_top',
               'basalt': 'basalt_top', 'polished_basalt': 'polished_basalt_top', 'ancient_debris': 'ancient_debris_top',
               'lily_pad': 'lily_pad', 'mud_brick_slab': 'mud_bricks', 'redstone_lamp': 'redstone_lamp', 'beacon': 'beacon',
               'glass_pane': 'glass', 'iron_bars': 'iron_bars', 'stonecutter': 'stonecutter_top', 'loom': 'loom_top',
               'smithing_table': 'smithing_table_top', 'cartography_table': 'cartography_table_top', 'fletching_table': 'fletching_table_top',
               'target': 'target_top', 'beehive': 'beehive_end', 'bee_nest': 'bee_nest_top', 'respawn_anchor': 'respawn_anchor_top',
               'lodestone': 'lodestone_top', 'deepslate': 'deepslate_top', 'quartz_pillar': 'quartz_pillar_top',
               'purpur_pillar': 'purpur_pillar_top', 'muddy_mangrove_roots': 'muddy_mangrove_roots_top', 'mangrove_roots': 'mangrove_roots_top',
               'sculk_sensor': 'sculk_sensor_top', 'crimson_nylium': 'crimson_nylium', 'warped_nylium': 'warped_nylium',
               'big_dripleaf': 'big_dripleaf_top', 'sea_pickle': 'sea_pickle', 'suspicious_sand': 'suspicious_sand_0',
               'suspicious_gravel': 'suspicious_gravel_0', 'rooted_dirt': 'rooted_dirt', 'snow_layer': 'snow'}
    if nom in special: return special[nom]
    for c in (nom + '_top', nom):
        if moyenne(c) is not None: return c
    for suf in ('_stairs', '_slab', '_wall', '_fence_gate', '_fence', '_pressure_plate', '_button', '_trapdoor', '_door'):
        if nom.endswith(suf):
            base = nom[:-len(suf)]
            if suf in ('_trapdoor', '_door') and moyenne(nom) is not None: return nom
            for c in (base + '_planks', base + 's', base, base + '_block', base.replace('brick', 'bricks'),
                      base.replace('tile', 'tiles'), base + '_top'):
                if moyenne(c) is not None: return c
    if nom.endswith('_carpet'):
        return nom[:-7] + '_wool'
    if nom.endswith('_wood'): return nom[:-5] + '_log'
    if nom.endswith('_hyphae'): return nom[:-7] + '_stem'
    if nom.endswith('_log') or nom.endswith('_stem'): return nom + '_top'
    if nom.endswith('_glass_pane'): return nom[:-5]
    if nom.endswith('_wall_banner') or nom.endswith('_banner'): return None
    if nom.endswith('_concrete_powder'): return nom
    if nom.endswith('_coral_block') or nom.endswith('_coral'): return nom
    return None


@lru_cache(None)
def couleur(nom, biome):
    """Couleur RGB (0..255) d'un bloc vu d'en haut, dans un biome."""
    f = fichier_de(nom)
    c = moyenne(f) if f else None
    if c is None:
        for k, v in SECOURS.items():
            if nom == k or nom.endswith('_' + k): return rgb(v)
        return rgb(0x8A8A8A)
    c = c.copy()
    if nom in ('grass_block',) or f == 'grass_block_top':
        c = c / 255.0 * teinte(biome, 'herbe')
    elif nom.endswith('_leaves') or nom == 'vine':
        if nom in FEUILLES_FIXES: c = c / 255.0 * rgb(FEUILLES_FIXES[nom])
        elif nom not in FEUILLES_SANS_TEINTE: c = c / 255.0 * teinte(biome, 'feuille')
        c = c * 0.82
    elif nom == 'water':
        c = c / 255.0 * teinte(biome, 'eau')
    elif nom == 'lily_pad':
        c = c / 255.0 * rgb(0x208030)
    return c


if __name__ == '__main__':
    # python3 couleurs.py --cache : garde les moyennes des textures et les teintes des biomes (à refaire si le jeu change)
    import json, sys
    if '--cache' in sys.argv:
        d = {}
        for f in sorted(os.listdir(os.path.join(TEX, 'block'))):
            if f.endswith('.png'):
                m = moyenne(f[:-4])
                if m is not None: d[f[:-4]] = [round(float(x), 1) for x in m]
        for b in CLIMAT:
            for q in ('herbe', 'feuille'):
                d[q + ':' + b] = [round(float(x), 1) for x in teinte(b, q)]
        json.dump(d, open(CACHE, 'w'), separators=(',', ':'), sort_keys=True)
        print('CACHE', len(d), os.path.getsize(CACHE))
