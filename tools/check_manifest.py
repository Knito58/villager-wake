"""Offline check after the build: the CurseForge manifest must hold exactly the mods of prism-index.

(1.0.0 once shipped a second Create jar that packwiz had added as a dependency.)
Usage: python3 tools/check_manifest.py dist/villager-wake-X.zip prism-index instance/shaderpacks
"""
import glob, json, sys, tomllib, zipfile

zpath, folders = sys.argv[1], sys.argv[2:]
m = json.loads(zipfile.ZipFile(zpath).read('manifest.json'))
got = {(str(f['projectID']), str(f['fileID'])) for f in m['files']}
want, name = set(), {}
for folder in folders:
    for f in glob.glob(f'{folder}/*.pw.toml'):
        d = tomllib.load(open(f, 'rb'))
        cf = d.get('update', {}).get('curseforge')
        if cf:
            k = (str(cf['project-id']), str(cf['file-id']))
            want.add(k); name[k[0]] = d['name']
bad = False
for pid, fid in sorted(want - got):
    print(f'MISSING in manifest: {name[pid]} (project {pid}, file {fid})'); bad = True
for pid, fid in sorted(got - want):
    print(f'EXTRA in manifest, not in prism-index: project {pid}, file {fid}'
          + (f' ({name[pid]}, other file)' if pid in name else '')); bad = True
dups = len(m['files']) - len(got)
if dups:
    print(f'{dups} duplicate manifest entries'); bad = True
print(f'manifest: {len(got)} files, prism-index: {len(want)} files -> ' + ('FAIL' if bad else 'OK'))
sys.exit(1 if bad else 0)
