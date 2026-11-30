"""Read-only inventory of native NSR evidence; no automatic scientific promotion."""
import hashlib
from workbench.paths import data_root
import json
from pathlib import Path
import time

from workbench.symbolic_queue import transaction

GRADES = ('unassessed', 'raw', 'executed', 'reported', 'diagnostic', 'proposed')
VALIDITIES = ('unknown', 'scoped', 'invalidated', 'superseded')
EVIDENCE_DIRECTORIES = (('experiments/plans', 'plan'), ('experiments/manifests', 'manifest'),
                        ('experiments/results', 'result'), ('batches', 'batch'))
MAX_JSON_BYTES = 2 * 1024 * 1024


def initialize(db):
    db.executescript('''
      CREATE TABLE IF NOT EXISTS catalog_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS artifacts(
        id INTEGER PRIMARY KEY, path TEXT NOT NULL, sha256 TEXT NOT NULL,
        kind TEXT NOT NULL, bytes INTEGER NOT NULL, metadata TEXT NOT NULL,
        first_seen REAL NOT NULL, last_seen REAL NOT NULL, current INTEGER NOT NULL,
        UNIQUE(path,sha256));
      CREATE TABLE IF NOT EXISTS artifact_reviews(
        id INTEGER PRIMARY KEY, artifact_id INTEGER NOT NULL REFERENCES artifacts(id),
        grade TEXT NOT NULL, validity TEXT NOT NULL, note TEXT NOT NULL, created REAL NOT NULL);
      CREATE INDEX IF NOT EXISTS artifact_review_lookup ON artifact_reviews(artifact_id,id);
      INSERT OR IGNORE INTO catalog_meta VALUES('schema','1');
    ''')
    if db.execute("SELECT value FROM catalog_meta WHERE key='schema'").fetchone()[0] != '1':
        raise ValueError('Unsupported catalog schema')


def candidates(root):
    for folder, kind in EVIDENCE_DIRECTORIES:
        base = (data_root(root) if folder == 'batches' else root) / folder
        if not base.is_dir() or base.is_symlink() or base.resolve() != base:
            continue
        for path in sorted(base.rglob('*')):
            if (path.is_symlink() or not path.is_file() or path.resolve() != path or
                path.suffix not in ('.json', '.jsonl', '.stdout', '.log')):
                continue
            label = kind
            if kind == 'batch':
                label = {'manifest.json':'batch_manifest','intent.json':'batch_intent',
                         'receipt.json':'batch_receipt','result.json':'batch_result',
                         'result.json.run.json':'batch_sidecar'}.get(path.name,'batch_file')
            yield path, label
    for path in sorted((root / 'experiments').glob('*.jsonl')):
        if path.is_file() and not path.is_symlink() and path.resolve() == path:
            yield path, 'legacy_result'


def inspect(path):
    before = path.stat()
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024), b''):
            digest.update(block)
    meta = {}
    if path.suffix == '.json' and before.st_size <= MAX_JSON_BYTES:
        try:
            obj = json.loads(path.read_bytes())
            if isinstance(obj,dict):
                for key in ('schema','name','protocol','purpose','producer_revision','status','job_id','error','verification'):
                    if key in obj:
                        meta[key] = obj[key]
                if isinstance(obj.get('jobs'), list):
                    meta['declared_jobs'] = len(obj['jobs'])
                if isinstance(obj.get('groups'), list):
                    meta['declared_groups'] = len(obj['groups'])
        except (ValueError, UnicodeError):
            meta['parse_error'] = True
    after = path.stat()
    if (before.st_size,before.st_mtime_ns,before.st_ino) != (after.st_size,after.st_mtime_ns,after.st_ino):
        raise OSError('file changed during scan')
    return digest.hexdigest(), before.st_size, meta



def inspect_version(db, root, artifact_id):
    """Read exactly the indexed version of a small JSON artifact."""
    if type(artifact_id) is not int:
        raise ValueError('Artifact ID must be an integer from the evidence list')
    row = db.execute('SELECT path,sha256,bytes,current FROM artifacts WHERE id=?',
                     (artifact_id,)).fetchone()
    if row is None:
        raise ValueError('Unknown artifact version')
    relative, digest, size, current = row
    if not current:
        raise ValueError('This version is historical or missing')
    if Path(relative).suffix != '.json' or size > MAX_JSON_BYTES:
        raise ValueError('Preview supports JSON artifacts up to 2 MiB')
    root = Path(root).resolve()
    if Path(relative).parts[:1] == ('batches',):
        root = data_root(root)
    path = root / relative
    if (not any((root / folder) in path.parents for folder, _ in EVIDENCE_DIRECTORIES)
            or path.resolve() != path or not path.is_file()):
        raise ValueError('Artifact path changed. Rescan the evidence registry.')
    try:
        with path.open('rb') as stream:
            data = stream.read(MAX_JSON_BYTES + 1)
    except OSError as exc:
        raise ValueError('Artifact is unavailable. Rescan the evidence registry.') from exc
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('Artifact contents changed. Rescan the evidence registry.')
    try:
        content = json.loads(data)
        json.dumps(content, allow_nan=False)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise ValueError('The indexed artifact does not contain valid JSON') from exc
    return {'path': relative, 'sha256': digest, 'content': content}


def scan(db, root):
    root = Path(root).resolve()
    now = time.time()
    errors = []
    count = 0
    with transaction(db):
        # Mark old versions absent from the latest observation; retain their history.
        db.execute('UPDATE artifacts SET current=0')
        for path, kind in candidates(root):
            rel = path.relative_to(data_root(root) if kind.startswith('batch') else root).as_posix()
            try:
                digest, size, meta = inspect(path)
            except OSError as exc:
                errors.append({'path':rel,'error':str(exc)})
                # Preserve last known state rather than infer absence after a read error.
                db.execute('UPDATE artifacts SET current=1 WHERE id=(SELECT id FROM artifacts WHERE path=? ORDER BY last_seen DESC,id DESC LIMIT 1)',(rel,))
                continue
            db.execute('''INSERT INTO artifacts(path,sha256,kind,bytes,metadata,first_seen,last_seen,current)
                          VALUES(?,?,?,?,?,?,?,1) ON CONFLICT(path,sha256) DO UPDATE SET
                          kind=excluded.kind,last_seen=excluded.last_seen,current=1''',
                       (rel,digest,kind,size,json.dumps(meta,allow_nan=False),now,now))
            count += 1
        db.execute("INSERT INTO catalog_meta VALUES('last_scan',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(str(now),))
        db.execute("INSERT INTO catalog_meta VALUES('scan_errors',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(errors),))
    return {'indexed':count,'errors':errors}


def annotate(db, artifact_id, grade, validity, note):
    if (type(artifact_id) is not int or grade not in GRADES or validity not in VALIDITIES or
        not isinstance(note,str) or not note.strip() or len(note)>4000):
        raise ValueError('Select a grade and validity; include a review note of 1–4000 characters')
    with transaction(db):
        if not db.execute('SELECT 1 FROM artifacts WHERE id=?',(artifact_id,)).fetchone():
            raise ValueError('Unknown artifact version')
        db.execute('INSERT INTO artifact_reviews(artifact_id,grade,validity,note,created) VALUES(?,?,?,?,?)',
                   (artifact_id,grade,validity,note,time.time()))
    return {'ok':True}


def snapshot(db):
    items = []
    for row in db.execute('''SELECT a.id,a.path,a.sha256,a.kind,a.bytes,a.metadata,a.current,a.first_seen,a.last_seen,
                            r.grade,r.validity,r.note FROM artifacts a LEFT JOIN artifact_reviews r ON
                            r.id=(SELECT max(id) FROM artifact_reviews WHERE artifact_id=a.id)
                            ORDER BY a.current DESC,a.path,a.id DESC'''):
        ident,path,digest,kind,size,meta,current,first,last,grade,validity,note = row
        history = [dict(grade=g,validity=v,note=n,created=t) for g,v,n,t in db.execute(
            'SELECT grade,validity,note,created FROM artifact_reviews WHERE artifact_id=? ORDER BY id',(ident,))]
        items.append(dict(id=ident,path=path,sha256=digest,kind=kind,bytes=size,metadata=json.loads(meta),
                          current=bool(current),previewable=bool(current and Path(path).suffix == '.json'
                                                                    and size <= MAX_JSON_BYTES),
                          first_seen=first,last_seen=last,grade=grade or 'unassessed',
                          validity=validity or 'unknown',note=note or '',reviews=history))
    meta = dict(db.execute('SELECT key,value FROM catalog_meta'))
    return dict(artifacts=items,grades=GRADES,validities=VALIDITIES,last_scan=meta.get('last_scan'),
                errors=json.loads(meta.get('scan_errors','[]')))


if __name__ == '__main__':
    from workbench.apparatus import open_db, ROOT
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['scan','list'])
    args = parser.parse_args()
    db = open_db()
    try:
        print(json.dumps(scan(db,ROOT) if args.action=='scan' else snapshot(db),indent=2))
    finally:
        db.close()
