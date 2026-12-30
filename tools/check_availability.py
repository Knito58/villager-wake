"""Check that every mod in prism-index/ (and the shader packs) is still online before a pack is built.

Prism's "up to date" does not notice deleted CurseForge projects or files, and CurseForge rejects a
pack whose manifest contains one. This script asks the CurseForge API (Modrinth API for Modrinth
entries) about every pinned project and file, and about the required dependencies of each file.

Usage: python3 tools/check_availability.py [folder ...] [--exclude tools/availability-exclude.txt]
Defaults to prism-index and instance/shaderpacks. Needs the CurseForge API key in the environment variable CF_API_KEY (the workflows fill it from the repository secret CF_API_KEY).
Exit code 0 = all fine, 1 = something is gone, 2 = could not check (no key, API down).
Writes the result as Markdown to stdout and to $GITHUB_STEP_SUMMARY when set.
"""
import glob, json, os, sys, tomllib, urllib.error, urllib.request

CF = os.environ.get('CF_API_BASE', 'https://api.curseforge.com')
MR = os.environ.get('MR_API_BASE', 'https://api.modrinth.com')
UA = 'Knito58/villager-wake availability check'
PROJECT_OK = {4}                       # ModStatus: 4 = Approved
FILE_OK = {4, 10}                      # FileStatus: 4 = Approved, 10 = Released
PROJECT_STATUS = {1: 'new', 2: 'changes required', 3: 'under soft review', 4: 'approved', 5: 'rejected',
                  6: 'changes made', 7: 'inactive', 8: 'abandoned', 9: 'deleted', 10: 'under review'}
FILE_STATUS = {1: 'processing', 2: 'changes required', 3: 'under review', 5: 'rejected', 6: 'malware detected',
               7: 'deleted', 8: 'archived', 9: 'testing', 11: 'ready for review', 12: 'deprecated',
               13: 'baking', 14: 'awaiting publishing', 15: 'failed publishing'}
REQUIRED = 3                           # CurseForge relationType 3 = required dependency


def esc(t):
    return str(t).replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')


def esc_prop(t):
    return esc(t).replace(':', '%3A').replace(',', '%2C')


def summary(text):
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        open(os.environ['GITHUB_STEP_SUMMARY'], 'a').write(text + '\n')


def fail_exit(msg):
    """Exit 2 = the check itself could not run (no key, API refused, network). Says so loudly."""
    print(f'::error title=Availability check could not run::{esc(msg)}')
    print(f'Cannot check: {msg}', file=sys.stderr)
    summary(f'# Mod availability check\n\n## COULD NOT RUN (exit 2)\n\n{msg}\n\nThis is not a missing mod: the CurseForge API could not be queried.')
    sys.exit(2)


def http(url, body=None, headers=None):
    h = {'User-Agent': UA, 'Accept': 'application/json', **(headers or {})}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=data, headers=h)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code in (401, 403):
                fail_exit(f'{url} answered HTTP {e.code} {body_of(e)}. The secret CF_API_KEY must be an API key from console.curseforge.com (API keys), not the author upload token from authors.curseforge.com.')
            if attempt == 2:
                fail_exit(f'{url} answered HTTP {e.code} {body_of(e)}')
        except Exception as e:
            if attempt == 2:
                fail_exit(f'{url}: {e}')


def body_of(e):
    try:
        return e.read(300).decode('utf-8', 'replace').strip()
    except Exception:
        return ''


def load_exclusions(path):
    ex = {}
    if path and os.path.exists(path):
        for line in open(path, encoding='utf-8'):
            line = line.strip()
            if line and not line.startswith('#'):
                pid, _, why = line.partition('#')
                ex[pid.split()[0]] = why.strip() or 'excluded on purpose'
    return ex


def chunks(xs, n=50):
    xs = list(xs)
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def main():
    args = sys.argv[1:]
    exclude = 'tools/availability-exclude.txt'
    if '--exclude' in args:
        i = args.index('--exclude')
        exclude = args[i + 1]
        del args[i:i + 2]
    folders = args or ['prism-index', 'instance/shaderpacks']
    exclusions = load_exclusions(exclude)

    entries = []
    for folder in folders:
        for f in sorted(glob.glob(f'{folder}/*.pw.toml')):
            d = tomllib.load(open(f, 'rb'))
            upd = d.get('update', {})
            deps = {str(x['addonId']) for x in d.get('x-prismlauncher-dependencies', [])
                    if x.get('type') == 'REQUIRED' and 'addonId' in x}
            if 'curseforge' in upd:
                cf = upd['curseforge']
                entries.append(dict(name=d['name'], kind='cf', pid=str(cf['project-id']), fid=str(cf['file-id']),
                                    deps=deps, src=f))
            elif 'modrinth' in upd:
                mr = upd['modrinth']
                entries.append(dict(name=d['name'], kind='mr', pid=str(mr.get('mod-id', '')), fid=str(mr['version']),
                                    deps=set(), src=f))
            else:
                entries.append(dict(name=d['name'], kind='none', pid='', fid='', deps=set(), src=f))

    problems, excluded, warnings = [], [], []
    names = {e['pid']: e['name'] for e in entries if e['kind'] == 'cf'}
    cf_entries = [e for e in entries if e['kind'] == 'cf']
    mr_entries = [e for e in entries if e['kind'] == 'mr']

    for e in entries:
        if e['kind'] == 'none':
            problems.append((e['name'], f'no CurseForge or Modrinth id in {e["src"]}', []))

    def report(pid, label, why, needed_by):
        if pid in exclusions:
            excluded.append((label, f'{why} (excluded: {exclusions[pid]})', needed_by))
        else:
            problems.append((label, why, needed_by))

    if cf_entries:
        key = os.environ.get('CF_API_KEY', '').strip()
        if not key:
            fail_exit('environment variable CF_API_KEY is empty (repository secret CF_API_KEY missing? It must be a key from console.curseforge.com)')
        hdr = {'x-api-key': key}
        projects, files = {}, {}
        for ch in chunks({e['pid'] for e in cf_entries}):
            r = http(f'{CF}/v1/mods', {'modIds': [int(x) for x in ch]}, hdr)
            for p in (r or {}).get('data', []):
                projects[str(p['id'])] = p
        for ch in chunks({e['fid'] for e in cf_entries}):
            r = http(f'{CF}/v1/mods/files', {'fileIds': [int(x) for x in ch]}, hdr)
            for f in (r or {}).get('data', []):
                files[str(f['id'])] = f

        # required dependencies: the API's own file data plus what Prism recorded
        dep_of = {}
        for e in cf_entries:
            f = files.get(e['fid'])
            ids = set(e['deps'])
            if f:
                ids |= {str(x['modId']) for x in f.get('dependencies', []) if x.get('relationType') == REQUIRED}
            for dpid in ids:
                dep_of.setdefault(dpid, []).append(e['name'])
        for ch in chunks([d for d in dep_of if d not in projects]):
            r = http(f'{CF}/v1/mods', {'modIds': [int(x) for x in ch]}, hdr)
            for p in (r or {}).get('data', []):
                projects[str(p['id'])] = p

        for e in cf_entries:
            p, f = projects.get(e['pid']), files.get(e['fid'])
            label = f'{e["name"]} (project {e["pid"]}, file {e["fid"]})'
            needed = sorted(dep_of.get(e['pid'], []))
            if p is None:
                report(e['pid'], label, 'project no longer exists on CurseForge', needed)
                continue
            st = p.get('status')
            if st not in PROJECT_OK:
                report(e['pid'], label, f'project status is "{PROJECT_STATUS.get(st, st)}"', needed)
            if p.get('allowModDistribution') is False:
                report(e['pid'], label, 'author forbids distribution in modpacks', needed)
            if f is None:
                report(e['pid'], label, 'file no longer exists on CurseForge', needed)
            else:
                fs = f.get('fileStatus')
                if fs not in FILE_OK:
                    report(e['pid'], label, f'file status is "{FILE_STATUS.get(fs, fs)}"', needed)
                if f.get('isAvailable') is False:
                    report(e['pid'], label, 'file is marked unavailable', needed)

        for dpid, who in sorted(dep_of.items()):
            if dpid in names:
                continue   # pack member, checked above
            p = projects.get(dpid)
            label = f'dependency {p["name"] if p else "?"} (project {dpid})'
            if p is None:
                report(dpid, label, 'required dependency no longer exists on CurseForge', sorted(who))
            elif p.get('status') not in PROJECT_OK:
                report(dpid, label, f'required dependency has status "{PROJECT_STATUS.get(p.get("status"), p.get("status"))}"', sorted(who))
            else:
                warnings.append((label, 'is online', sorted(who)))

    for e in mr_entries:
        v = http(f'{MR}/v2/version/{e["fid"]}')
        label = f'{e["name"]} (Modrinth version {e["fid"]})'
        if v is None:
            problems.append((label, 'version no longer exists on Modrinth', []))
        for dep in (v or {}).get('dependencies', []):
            if dep.get('dependency_type') == 'required' and dep.get('project_id'):
                if http(f'{MR}/v2/project/{dep["project_id"]}') is None:
                    problems.append((f'dependency Modrinth project {dep["project_id"]}', 'no longer exists on Modrinth', [e['name']]))

    out = ['# Mod availability check', '', f'{len(cf_entries)} CurseForge and {len(mr_entries)} Modrinth entries checked.', '']
    if problems:
        out += [f'## FAIL: {len(problems)} problem(s)', '']
        for label, why, needed in problems:
            out.append(f'- **{label}**: {why}' + (f'. Needed by: {", ".join(needed)}' if needed else ''))
        out.append('')
    else:
        out += ['## PASS: every mod and required dependency is online', '']
    if excluded:
        out += ['## Excluded on purpose (not counted)', '']
        out += [f'- {l}: {w}' + (f'. Needed by: {", ".join(n)}' if n else '') for l, w, n in excluded]
        out.append('')
    if warnings:
        out += ['## Dependencies outside the pack (informational, all online, not checked further)', '',
                'CurseForge marks these as required for the mods named; they are not in prism-index, so they are not shipped.', '']
        out += [f'- {l}. Marked required by: {", ".join(n)}' for l, w, n in warnings]
        out.append('')
    text = '\n'.join(out)
    print(text)
    summary(text)
    for label, why, needed in problems:
        print(f'::error title=Mod unavailable: {esc_prop(label)}::{esc(why)}' + (f'. Needed by: {esc(", ".join(needed))}' if needed else ''))
    sys.exit(1 if problems else 0)


main()
