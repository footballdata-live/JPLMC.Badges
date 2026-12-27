#!/usr/bin/env python3
# =============================================================================
#  bouw_keeperstats_v1.0.py - cijfers per doelman (27/12/2026)
# =============================================================================
#  Schrijft keeperstats.json in de repo JPLMC.Badges: per doelman per club de
#  wedstrijden, minuten, clean sheets, reddingen, tegendoelpunten en gestopte
#  strafschoppen. Voor de artikels van VoetbalBot; de fanpages gebruiken het niet.
#
#  Staat volledig los van bouw_playerstats: een eigen bestand, een eigen
#  workflow. playerstats.json en zijn script worden enkel gelezen.
#
#  ZELFDE LOGICA, NIET GEKOPIEERD
#  De BSD-call, de verwerking van de incidents en het tijdvenster komen
#  rechtstreeks uit het nieuwste bouw_playerstats-script. Clean sheets zijn dus
#  per definitie dezelfde als op de fanpages. Het script vergelijkt dat ook en
#  meldt elk verschil in het veld "controle".
#
#  TEGENDOELPUNTEN tellen binnen het tijdvenster waarin de doelman op het veld
#  stond, nooit uit goals_conceded.
#
#  INCREMENTEEL, zoals playerstats: een getelde wedstrijd wordt niet opnieuw
#  opgehaald. Een wedstrijd waarvan de incidents nog niet kloppen met de
#  eindstand, wacht op de volgende run (na 24 uur telt ze toch).
#
#  GEBRUIK
#      BSD_KEY=... python3 bouw_keeperstats_v1.0.py
# =============================================================================

import glob
import importlib.util
import json
import os
import re
import sys
import time

UIT = 'keeperstats.json'


def laad_basis():
    """Het nieuwste bouw_playerstats-script als module."""
    def versie(p):
        return tuple(int(x) for x in re.findall(r'\d+', os.path.basename(p)))
    paden = sorted(glob.glob('bouw_playerstats_v*.py'), key=versie)
    if not paden:
        sys.exit('FOUT: geen bouw_playerstats-script gevonden')
    spec = importlib.util.spec_from_file_location('basis', paden[-1])
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)   # stopt zelf als BSD_KEY ontbreekt
    print('Logica uit %s' % paden[-1])
    return mod


def leeg():
    return {'wedstrijden': 0, 'minuten': 0, 'cleansheets': 0, 'reddingen': 0, 'tegen': 0, 'penaltys_gestopt': 0}


def verwerk(basis, eid, doelmannen, keepers):
    """Geeft 'ok' of 'wacht' terug."""
    ev = basis.bsd('/api/v2/events/%s/' % eid)
    if ev is None or (ev.get('status') or '').lower() not in basis.DONE_STATUS:
        return 'wacht'
    stats = basis.bsd('/api/v2/events/%s/player-stats/' % eid)
    incdata = basis.bsd('/api/v2/events/%s/incidents/' % eid)
    records = (stats or {}).get('player_stats') or []
    if not records or incdata is None:
        return 'wacht'
    ruwe = incdata.get('incidents') or []
    goals = len([x for x in ruwe if x.get('type') == 'goal'])
    if goals != (ev.get('home_score') or 0) + (ev.get('away_score') or 0):
        try:
            oud = time.time() - time.mktime(time.strptime(ev['event_date'][:19], '%Y-%m-%dT%H:%M:%S'))
        except Exception:
            oud = 0
        if oud <= basis.NOODREM_UREN * 3600:
            return 'wacht'
        print('  NOODREM event %s: doelpunten en eindstand kloppen niet, toch geteld' % eid)
    inc = basis.verwerk_incidents(ruwe)
    for r in records:
        pid, minuten = str(r.get('player_id')), r.get('minutes_played') or 0
        if pid not in doelmannen or not minuten:
            continue
        thuis = str(r.get('team_id')) == str(ev.get('home_team_id'))
        blok = keepers.setdefault(pid, {}).setdefault(str(ev['home_team_id'] if thuis else ev['away_team_id']), leeg())
        tegen = basis.tegendoelpunten_in_venster(pid, inc, thuis)
        blok['wedstrijden'] += 1
        blok['minuten'] += minuten
        blok['tegen'] += tegen
        blok['reddingen'] += r.get('saves') or 0
        blok['penaltys_gestopt'] += r.get('penalty_save') or 0
        if tegen == 0 and minuten >= 60:
            blok['cleansheets'] += 1
    return 'ok'


def main():
    basis = laad_basis()
    lees = lambda p: json.load(open(p, encoding='utf-8'))
    spelers = lees('players.json')['players']
    doelmannen = {k for k, v in spelers.items() if v.get('pos') == 'G'}
    vorig = lees(UIT) if os.path.exists(UIT) else {}
    keepers = vorig.get('keepers') or {}
    for blokken in keepers.values():
        for b in blokken.values():
            b.pop('naam', None)
    verwerkt = set(vorig.get('events_verwerkt') or [])

    nu, nieuw, wacht = time.time(), 0, []
    kandidaten = []
    for eid, m in lees('matches.json').items():
        try:
            t = time.mktime(time.strptime(m['event_date'][:19], '%Y-%m-%dT%H:%M:%S'))
        except Exception:
            continue
        if str(eid) not in verwerkt and t < nu:
            kandidaten.append((t, str(eid)))
    for _, eid in sorted(kandidaten):
        if verwerk(basis, eid, doelmannen, keepers) == 'ok':
            verwerkt.add(eid)
            nieuw += 1
        else:
            wacht.append(eid)
    print('%d nieuw, %d wachten nog: %s' % (nieuw, len(wacht), ', '.join(wacht) or '-'))
    if not nieuw:
        return

    # Zelfde wedstrijden, zelfde clean sheets en minuten als playerstats.json?
    ps, verschil = lees('playerstats.json'), []
    if set(ps.get('events_verwerkt') or []) == verwerkt:
        for pid, blokken in keepers.items():
            for club, b in blokken.items():
                p = ((ps.get('spelers') or {}).get(pid) or {}).get(club) or {}
                for veld in ('wedstrijden', 'minuten', 'cleansheets'):
                    if p.get(veld) != b[veld]:
                        verschil.append('%s %s: %s hier, %s in playerstats' % (pid, veld, b[veld], p.get(veld)))
        controle = 'gelijk aan playerstats.json' if not verschil else verschil
    else:
        controle = 'niet vergeleken: playerstats.json telt andere wedstrijden'

    uit = {
        'bron': 'BSD player-stats + incidents', 'seizoen': '2026-2027', 'competitie': 'Jupiler Pro League',
        'gegenereerd': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'controle': controle, 'wachten_nog': wacht,
        'events_verwerkt': sorted(verwerkt, key=int),
        'keepers': {pid: {club: dict(naam=spelers.get(pid, {}).get('naam'), **b) for club, b in blokken.items()}
                    for pid, blokken in sorted(keepers.items(), key=lambda x: int(x[0]))},
    }
    with open(UIT, 'w', encoding='utf-8') as f:
        json.dump(uit, f, ensure_ascii=False, indent=1)
    print('%s geschreven: %d doelmannen, %d wedstrijden, controle: %s' % (UIT, len(keepers), len(verwerkt), controle))


if __name__ == '__main__':
    main()
