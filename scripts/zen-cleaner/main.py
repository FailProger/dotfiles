#!/usr/bin/env python3
import json
import os
import re
import shutil
import sqlite3
import struct
from pathlib import Path


SRC = Path.home() / '.config/zen/Profiles'
DST = Path.home() / 'zen-profiles'
PROFILES = ['calm', 'scalpel']

SAFE_FILES = [
    'containers.json',
    'customKeys.json',
    'extension-preferences.json',
    'extension-settings.json',
    'handlers.json',
    'search.json.mozlz4',
    'zen-live-folders.jsonlz4',
    'zen-space-routing.jsonlz4',
    'zen-themes.json',
    'zen-boosts.jsonlz4',
    'xulstore.json',
]

REMOVE_EXACT = {
    'autoadmin.global_config_url',
    'browser.bookmarks.addedImportButton',
    'browser.bookmarks.editDialog.confirmationHintShowCount',
    'browser.download.dir',
    'browser.download.lastDir',
    'browser.newtabpage.activity-stream.impressionId',
    'browser.region.update.updated',
    'browser.search.lastSettingsCorruptTime',
    'browser.search.region',
    'browser.search.totalSearches',
    'browser.search.widget.lastUsed',
    'browser.sessionstore.upgradeBackup.latestBuildID',
    'browser.shell.defaultBrowserCheckCount',
    'browser.shell.mostRecentDateSetAsDefault',
    'browser.shell.mostRecentDefaultPromptSeen',
    'browser.shell.userDisabledDefaultCheck',
    'browser.startup.couldRestoreSession.count',
    'browser.startup.lastColdStartupCheck',
    'browser.urlbar.lastUrlbarSearchSeconds',
    'browser.urlbar.recentsearches.lastDefaultChanged',
    'datareporting.dau.cachedUsageProfileGroupID',
    'datareporting.dau.cachedUsageProfileID',
    'doh-rollout.home-region',
    'dom.push.userAgentID',
    'extensions.systemAddonSet',
    'gfx-shader-check.build-version',
    'gfx-shader-check.device-id',
    'gfx-shader-check.driver-version',
    'gfx-shader-check.ptr-size',
    'identity.fxaccounts.account.device.name',
    'idle.lastDailyNotification',
    'media.hardware-video-decoding.failed',
    'media.videocontrols.picture-in-picture.video-toggle.first-seen-secs',
    'nimbus.profileId',
    'places.database.lastMaintenance',
    'privacy.purge_trackers.last_purge',
    'sanity-test.device-id',
    'sanity-test.driver-version',
    'sanity-test.running',
    'sanity-test.version',
    'toolkit.profiles.storeID',
    'toolkit.startup.last_success',
    'toolkit.telemetry.cachedClientID',
    'toolkit.telemetry.cachedProfileGroupID',
    'ui.osk.debug.keyboardDisplayReason',
    'zen.mods.last-update',
    'zen.session-store.last-build-id',
    'zen.urlbar.suggestions-learner',
    'zen.workspaces.active',
}
REMOVE_PREFIXES = (
    'app.update.lastUpdateTime.',
    'browser.engagement.',
    'browser.laterrun.bookkeeping.',
    'browser.startup.homepage_override.',
    'browser.safebrowsing.provider.google5.lastupdatetime',
    'browser.safebrowsing.provider.google5.nextupdatetime',
    'browser.safebrowsing.provider.mozilla.lastupdatetime',
    'browser.safebrowsing.provider.mozilla.nextupdatetime',
    'captchadetection.',
    'extensions.dnr.',
    'extensions.getAddons.cache.',
    'extensions.lastAppBuildId',
    'extensions.lastAppVersion',
    'extensions.lastPlatformVersion',
    'gfx.blacklist.',
    'media.gmp',
    'services.settings.',
    'services.sync.',
    'storage.vacuum.',
    'zen.updates.',
)

PREF_RE = re.compile(r'^user_pref\("([^"]+)",\s*(.*)\);\s*$')


def decompress(data):
    if data[:8] != b'mozLz40\0':
        raise ValueError('bad magic')
    size = struct.unpack('<I', data[8:12])[0]
    src = data[12:]
    out = bytearray()
    i = 0
    n = len(src)
    while i < n:
        token = src[i]
        i += 1
        lit = token >> 4
        if lit == 15:
            while True:
                b = src[i]
                i += 1
                lit += b
                if b != 255:
                    break
        out += src[i:i+lit]
        i += lit
        if i >= n:
            break
        off = src[i] | (src[i+1] << 8)
        i += 2
        ml = token & 15
        if ml == 15:
            while True:
                b = src[i]
                i += 1
                ml += b
                if b != 255:
                    break
        ml += 4
        start = len(out) - off
        for j in range(ml):
            out.append(out[start + j])
    if len(out) != size:
        raise ValueError(f'size mismatch {len(out)} != {size}')
    return bytes(out)


def sanitize_prefs(text: str):
    out = [
        '// Sanitized profile copy for public sharing.',
        '// Personal data, saved credentials, browsing data and stable identifiers were removed.',
        '// Extension files and extension settings are included; see README.md.',
        '',
    ]
    removed = []
    for line in text.splitlines():
        m = PREF_RE.match(line)
        if not m:
            if line.startswith('//') or not line.strip():
                continue
            out.append(line)
            continue
        key = m.group(1)
        if key in REMOVE_EXACT or key.startswith(REMOVE_PREFIXES):
            removed.append(key)
            continue
        out.append(line)
    return '\n'.join(out) + '\n', removed


def sanitize_xulstore(path: Path) -> None:
    data = json.loads(path.read_text())
    for doc, values in list(data.items()):
        if not isinstance(values, dict):
            continue
        for win, props in list(values.items()):
            if win.startswith('place:'):
                del values[win]
                continue
            if isinstance(props, dict):
                for k in ('screenX', 'screenY', 'width', 'height', 'sizemode'):
                    props.pop(k, None)
                if not props:
                    del values[win]
        if not values:
            del data[doc]
    path.write_text(json.dumps(data, ensure_ascii=False,
                    separators=(',', ':')) + '\n')


def lz4_literal_block(data: bytes) -> bytes:
    n = len(data)
    out = bytearray(b'mozLz40\0')
    out += struct.pack('<I', n)
    out.append((min(n, 15) << 4) & 0xF0)
    if n >= 15:
        rem = n - 15
        while rem >= 255:
            out.append(255)
            rem -= 255
        out.append(rem)
    out += data
    return bytes(out)


def write_mozlz4(path: Path, obj) -> None:
    data = json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode()
    path.write_bytes(lz4_literal_block(data))
    assert decompress(path.read_bytes()) == data


def sanitize_search(path: Path) -> None:
    data = json.loads(decompress(path.read_bytes()))
    meta = data.get('metaData')
    if isinstance(meta, dict) and 'region' in meta:
        meta['region'] = 'unknown'
    write_mozlz4(path, data)


def read_uuid_map(prefs: Path) -> dict:
    text = prefs.read_text()
    m = re.search(
        r'user_pref\("extensions\.webextensions\.uuids",\s*"(.*)"\);', text)
    if not m:
        return {}
    try:
        return json.loads(m.group(1).replace('\\"', '"'))
    except Exception:
        return {}


def active_extensions(profile: Path) -> list:
    try:
        data = json.loads((profile / 'extensions.json').read_text())
    except Exception:
        return []
    return [
        a for a in data.get('addons', [])
        if isinstance(a, dict) and a.get('active') and a.get('type') == 'extension'
    ]


def backup_db(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    sc = sqlite3.connect(f'file:{src}?mode=ro', uri=True, timeout=10)
    dc = sqlite3.connect(str(dst))
    with dc:
        sc.backup(dc)
    dc.close()
    sc.close()


def db_name(path: Path):
    try:
        con = sqlite3.connect(f'file:{path}?mode=ro', uri=True, timeout=5)
        row = con.execute('select name from database').fetchone()
        con.close()
        return row[0] if row else None
    except Exception:
        return None


def decode_ublock_key(key: bytes) -> str:
    m = re.search(rb'0[\x20-\x7e]{3,}', key)
    if not m:
        return ''
    s = m.group(0).decode('latin1')
    return '0' + ''.join(chr(ord(c) - 1) for c in s[1:])


# Per-extension databases that are caches/logs/history, not settings.
SKIP_DBS = {
    ('uBlock0@raymondhill.net', 'uBlock0CacheStorage'),
    ('{e5b6e4ac-ec96-44f5-b257-e4d3c8291b41}', 'translationsHistory'),
    ('{e5b6e4ac-ec96-44f5-b257-e4d3c8291b41}', 'translatorsCache'),
    ('{036a55b4-5e72-4d05-a06c-cba2dfcc134a}', 'cacheList'),
    ('suziwen1@gmail.com', 'log-store'),
    ('suziwen1@gmail.com', 'zeroOmega-test'),
    ('suziwen1@gmail.com', 'keyval-store'),
    ('suziwen1@gmail.com', 'sync-store'),
}


def prune_ublock_settings(path: Path) -> None:
    con = sqlite3.connect(str(path))
    try:
        # The IDB schema uses triggers that call Firefox-only SQL functions.
        triggers = con.execute(
            "select name, sql from sqlite_master where type='trigger'").fetchall()
        for trig_name, _ in triggers:
            con.execute(f'drop trigger if exists "{trig_name}"')
        rows = con.execute('select key from object_data').fetchall()
        for (key,) in rows:
            decoded = decode_ublock_key(key)
            if decoded.startswith('0cache') or decoded in {
                '0assetCacheRegistry', '0assetSourceRegistry',
                '0requestStats', '0cacheManagedStorage',
            }:
                con.execute('delete from object_data where key=?', (key,))
        con.execute('delete from file')
        for _, trig_sql in triggers:
            if trig_sql:
                con.execute(trig_sql)
        con.commit()
        con.execute('VACUUM')
        con.commit()
    finally:
        con.close()


def prune_local_storage(path: Path, eid: str) -> None:
    con = sqlite3.connect(str(path))
    try:
        if eid == 'suziwen1@gmail.com':
            con.execute("delete from data where key='log'")
        elif eid == '{1018e4d6-728f-4b20-ad56-37578a4de76b}':
            con.execute("delete from data where key like 'cache:%'")
        con.commit()
        con.execute('VACUUM')
        con.commit()
    finally:
        con.close()


def copy_extension_storage(src: Path, dst: Path, eid: str) -> None:
    dst.mkdir(parents=True, exist_ok=True)
    if (src / '.metadata-v2').is_file():
        shutil.copy2(src / '.metadata-v2', dst / '.metadata-v2')
    if (src / 'ls' / 'usage').is_file():
        (dst / 'ls').mkdir(exist_ok=True)
        shutil.copy2(src / 'ls' / 'usage', dst / 'ls' / 'usage')
    ls = src / 'ls' / 'data.sqlite'
    if ls.is_file():
        (dst / 'ls').mkdir(exist_ok=True)
        target = dst / 'ls' / 'data.sqlite'
        backup_db(ls, target)
        prune_local_storage(target, eid)
    idb = src / 'idb'
    if idb.is_dir():
        for db in sorted(idb.glob('*.sqlite')):
            name = db_name(db)
            if name is None:
                continue
            if (eid, name) in SKIP_DBS:
                continue
            target = dst / 'idb' / db.name
            backup_db(db, target)
            if eid == 'uBlock0@raymondhill.net' and name == 'webExtensions-storage-local':
                prune_ublock_settings(target)
            files = db.with_suffix('').with_name(db.stem + '.files')
            # uBlock's .files directory is an orphaned filter-list cache.
            if files.is_dir() and not (eid == 'uBlock0@raymondhill.net' and name == 'webExtensions-storage-local'):
                shutil.copytree(files, dst / 'idb' / files.name)


def sanitize_places(src: Path, dst: Path) -> None:
    backup_db(src, dst)
    con = sqlite3.connect(str(dst))
    try:
        con.execute('PRAGMA foreign_keys=OFF')
        con.execute('DELETE FROM moz_historyvisits')
        con.execute('DELETE FROM moz_historyvisits_extra')
        con.execute('DELETE FROM moz_places_metadata')
        con.execute('DELETE FROM moz_places_metadata_search_queries')
        con.execute('DELETE FROM moz_inputhistory')
        con.execute('DELETE FROM moz_places_extra')
        con.execute('DELETE FROM moz_newtab_shortcuts_interaction')
        con.execute('DELETE FROM moz_newtab_story_click')
        con.execute('DELETE FROM moz_newtab_story_impression')
        con.execute('DELETE FROM moz_previews_tombstones')
        con.execute('DELETE FROM moz_bookmarks_deleted')
        con.execute('DELETE FROM moz_items_annos')
        con.execute('DELETE FROM moz_annos')
        con.execute('DELETE FROM moz_anno_attributes')
        con.execute('UPDATE moz_bookmarks SET keyword_id=NULL')
        con.execute('DELETE FROM moz_keywords')
        con.execute('DELETE FROM zen_bookmarks_workspaces_changes')
        con.execute(
            'DELETE FROM moz_places WHERE id NOT IN (SELECT fk FROM moz_bookmarks WHERE fk IS NOT NULL)')
        con.execute('UPDATE moz_places SET origin_id=NULL')
        con.execute('DELETE FROM moz_origins')
        con.execute("DELETE FROM moz_meta WHERE key LIKE 'origin_frecency_%'")
        con.execute('''
            UPDATE moz_places SET
                visit_count=0,
                last_visit_date=NULL,
                hidden=0,
                typed=0,
                frecency=-1,
                description=NULL,
                preview_image_url=NULL,
                alt_frecency=NULL,
                recalc_frecency=0,
                recalc_alt_frecency=0,
                foreign_count=(SELECT count(*) FROM moz_bookmarks b WHERE b.fk=moz_places.id)
        ''')
        con.commit()
        con.execute('VACUUM')
        con.execute('ANALYZE')
        con.commit()
    finally:
        con.close()
    for suffix in ('-wal', '-shm'):
        p = Path(str(dst) + suffix)
        if p.exists():
            p.unlink()


def sanitize_storage_db(src: Path, dst: Path, allowed_uuids: set) -> None:
    backup_db(src, dst)
    con = sqlite3.connect(str(dst))
    try:
        origins = con.execute('select origin from origin').fetchall()
        for (origin,) in origins:
            ok = False
            if origin.startswith('moz-extension://'):
                uuid = origin[len('moz-extension://'):].split('^', 1)[0]
                ok = uuid in allowed_uuids
            if not ok:
                con.execute('delete from origin where origin=?', (origin,))
        con.commit()
        con.execute('VACUUM')
        con.commit()
    finally:
        con.close()


def sanitize_extensions_json(src: Path, dst: Path, profile_src: Path) -> None:
    text = src.read_text()
    text = text.replace(str(profile_src), '__PROFILE_DIR__')
    text = text.replace('/home/programmer', '/home/user')
    dst.write_text(text)


def extension_list(profile: Path) -> str:
    src = profile / 'extensions.json'
    try:
        data = json.loads(src.read_text())
    except Exception:
        return f'# Extensions for profile {profile.name}\n\nCould not read extensions.json.\n'
    addons = []
    for a in data.get('addons', []):
        if not isinstance(a, dict):
            continue
        loc = a.get('defaultLocale') or {}
        name = loc.get('name') if isinstance(loc, dict) else None
        name = name or a.get('id') or '(unknown)'
        addons.append({
            'name': name,
            'id': a.get('id', ''),
            'version': a.get('version', ''),
            'type': a.get('type', ''),
            'active': bool(a.get('active')),
        })
    addons.sort(key=lambda x: (not x['active'], x['type'], x['name'].lower()))
    lines = [
        f'# Extensions in the "{profile.name}" profile',
        '',
        'The XPI files and extension settings are included in this sanitized profile.',
        'Caches, logs and history-like extension databases were removed.',
        '',
        '| Add-on | ID | Version | Type | Was active |',
        '| --- | --- | --- | --- | --- |',
    ]
    for a in addons:
        lines.append(f"| {a['name']} | `{a['id']}` | {a['version']} | {
                     a['type']} | {'yes' if a['active'] else 'no'} |")
    lines.append('')
    return '\n'.join(lines)


def main() -> None:
    if DST.exists():
        shutil.rmtree(DST)
    (DST / 'Profiles').mkdir(parents=True)
    report = {}
    for name in PROFILES:
        src = SRC / name
        dst = DST / 'Profiles' / name
        dst.mkdir()

        if (src / 'chrome').is_dir():
            shutil.copytree(src / 'chrome', dst / 'chrome', symlinks=False)

        if (src / 'extensions').is_dir():
            shutil.copytree(src / 'extensions', dst /
                            'extensions', symlinks=False)
        if (src / 'extensions.json').is_file():
            sanitize_extensions_json(
                src / 'extensions.json', dst / 'extensions.json', src)

        for fname in SAFE_FILES:
            s = src / fname
            if not s.exists() or s.is_symlink() or not s.is_file():
                continue
            shutil.copy2(s, dst / fname)

        if not (dst / 'zen-boosts.jsonlz4').exists():
            write_mozlz4(dst / 'zen-boosts.jsonlz4', {})
        if not (dst / 'zen-live-folders.jsonlz4').exists():
            write_mozlz4(dst / 'zen-live-folders.jsonlz4', [])
        if not (dst / 'zen-space-routing.jsonlz4').exists():
            write_mozlz4(dst / 'zen-space-routing.jsonlz4', {
                'routes': [],
                'defaultRouteExternal': 'most-recent-space',
            })

        prefs_text = (src / 'prefs.js').read_text()
        clean_prefs, removed = sanitize_prefs(prefs_text)
        clean_prefs = clean_prefs.replace('/home/programmer', '/home/user')
        (dst / 'prefs.js').write_text(clean_prefs)

        if (dst / 'search.json.mozlz4').exists():
            sanitize_search(dst / 'search.json.mozlz4')
        if (dst / 'xulstore.json').exists():
            sanitize_xulstore(dst / 'xulstore.json')

        uuids = read_uuid_map(src / 'prefs.js')
        active = active_extensions(src)
        allowed_uuids = {uuids[a['id']] for a in active if uuids.get(a['id'])}
        active_ids = {a['id'] for a in active}
        storage_src = src / 'storage'
        storage_dst = dst / 'storage'
        if storage_src.is_dir() and allowed_uuids:
            storage_dst.mkdir()
            for eid, uid in uuids.items():
                if eid not in active_ids:
                    continue
                for d in sorted((storage_src / 'default').glob(f'moz-extension+++{uid}*')):
                    if not d.is_dir():
                        continue
                    copy_extension_storage(
                        d, storage_dst / 'default' / d.name, eid)
            if (src / 'storage.sqlite').is_file():
                sanitize_storage_db(src / 'storage.sqlite',
                                    dst / 'storage.sqlite', allowed_uuids)

        if name == 'scalpel' and (src / 'places.sqlite').is_file():
            sanitize_places(src / 'places.sqlite', dst / 'places.sqlite')

        (dst / 'extensions-list.md').write_text(extension_list(src))
        report[name] = removed

    for root, dirs, files in os.walk(DST):
        os.chmod(root, 0o755)
        for f in files:
            os.chmod(os.path.join(root, f), 0o644)

    print('Built', DST)
    for name, removed in report.items():
        print(f'{name}: removed {len(removed)} prefs')


if __name__ == '__main__':
    main()
