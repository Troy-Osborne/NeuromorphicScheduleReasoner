"""Revisioned declarative workspaces shared by human and system authors."""
import argparse
import json
from pathlib import Path
import re
import time
from workbench import native as N, symbolic_queue as Q

WIDGETS = ('worker','native_runs','campaigns','packs','evidence','controls')
AUTHORS = ('human','system','joint')


def initialize(db):
    db.execute('''CREATE TABLE IF NOT EXISTS wb_layouts(name TEXT NOT NULL, revision INTEGER NOT NULL,
       body TEXT NOT NULL, author TEXT NOT NULL, created REAL NOT NULL, PRIMARY KEY(name,revision))''')


def save(db,data):
    if (type(data) is not dict or set(data)!={'name','title','widgets','enabled','author','expected_revision'}
        or type(data['name']) is not str or not re.fullmatch('[a-z][a-z0-9_]{0,39}',data['name'])
        or type(data['title']) is not str or not 1<=len(data['title'].strip())<=80
        or type(data['widgets']) is not list or not 1<=len(data['widgets'])<=len(WIDGETS)
        or any(type(w) is not str or w not in WIDGETS for w in data['widgets'])
        or len(set(data['widgets']))!=len(data['widgets']) or type(data['enabled']) is not bool
        or data['author'] not in AUTHORS or type(data['expected_revision']) is not int or data['expected_revision']<0):
        raise ValueError('Invalid declarative workspace')
    with Q.transaction(db):
        rev=db.execute('SELECT COALESCE(MAX(revision),0) FROM wb_layouts WHERE name=?',(data['name'],)).fetchone()[0]
        if rev!=data['expected_revision']:
            raise ValueError(f'Workspace revision conflict: expected {data["expected_revision"]}, current {rev}; reload before editing')
        body={k:data[k] for k in ('name','title','widgets','enabled')}
        db.execute('INSERT INTO wb_layouts VALUES(?,?,?,?,?)',(data['name'],rev+1,N.canonical(body),data['author'],time.time()))
    return dict(name=data['name'],revision=rev+1,author=data['author'])


def snapshot(db):
    rows=db.execute('''SELECT name,revision,body,author,created FROM wb_layouts x
      WHERE revision=(SELECT max(revision) FROM wb_layouts WHERE name=x.name) ORDER BY name''')
    return [dict(json.loads(body),revision=rev,author=author,created=created) for _,rev,body,author,created in rows]


def history(db,name):
    return [dict(json.loads(body),revision=rev,author=author,created=created) for rev,body,author,created in db.execute('SELECT revision,body,author,created FROM wb_layouts WHERE name=? ORDER BY revision',(name,))]


def main():
    from workbench import apparatus as A
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='action',required=True)
    s.add_parser('save').add_argument('file',type=Path);s.add_parser('history').add_argument('name');s.add_parser('list')
    a=p.parse_args();db=A.open_db()
    try:
        if a.action=='save':
            from workbench.queue_pack import read
            result=save(db,read(a.file))
        elif a.action=='history': result=history(db,a.name)
        else: result=snapshot(db)
        print(json.dumps(result,indent=2,allow_nan=False))
    finally: db.close()


if __name__=='__main__': main()
