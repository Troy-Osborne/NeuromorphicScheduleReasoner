"""Independent per-tick replay of a fixed, stateless Boolean handover.

No live actions or evidence promotion. A successful replay is a model witness.
"""
from pathlib import Path
from compiler import model as M
from supervisor.neural_bridge import read

HERE = Path(__file__).parent

def fixture():
    return read(HERE / 'fixture.json')

def pins():
    root=HERE.parent.parent
    paths=[HERE/'fixture.json', HERE/'model.json', HERE/'planner.pl', Path(__file__),
           root/'supervisor'/'protocol.pl',root/'supervisor'/'model.pl']
    import hashlib
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}

def seal(report):
    body={'schema':'nsr.collective_receipt_input/1','fixture_sha256':M.digest(fixture()),
          'sources':pins(),'proposal':report}
    return dict(id=M.digest(body),**body)

def replay(f,w,events):
    require=M.require
    require(w['permission']=='granted' and w['spare_owner'] is None,'No recruitment permission or exclusive port')
    require(type(events) is list and len(events)==4,'Event count')
    schedule={}
    for e in events:
        require(M.exact(e,'tick action member') and M.integer(e['tick'],1,f['horizon']-1),'Event fields or tick')
        require(e['tick'] not in schedule,'Concurrent events unsupported')
        schedule[e['tick']]=(e['action'],e['member'])
    require([e['tick'] for e in events]==sorted(schedule),'Event order')
    members={'anchor','old'}; ready=set(members); active='old'; recruited=None; rows=[]
    c=f['components']
    for tick in range(f['horizon']):
        if tick in schedule:
            action,member=schedule[tick]
            if action=='recruit':
                require(member=='spare' and member not in members and recruited is None,'Invalid recruit')
                require(c['anchor']['output_type']=='bit' and c[member]['input_type']=='bit_pair','Port type mismatch')
                members.add(member); recruited=tick
            elif action=='ready':
                require(member=='spare' and member in members-ready and recruited is not None and tick-recruited>=f['construction_ticks'],'Not constructed')
                ready.add(member)
            elif action=='switch':
                require(member=='spare' and member in ready and active=='old','Switch before ready')
                active=member
            elif action=='release':
                require(member=='old' and member in members and active!=member,'Release active member')
                members.remove(member);ready.remove(member)
            else: raise ValueError('Unknown action')
        require(active in ready and 'anchor' in ready,'Output unavailable')
        require('old' not in members or tick<f['old_available_until'],'Failed old member retained')
        require(len(members)<=f['compute_capacity'],'Compute capacity exceeded')
        require(len(members-{'anchor'})<=c['anchor']['output_capacity'],'Anchor port capacity exceeded')
        require(c[active]['output_type']=='bit' and c[active]['port_capacity']==1,'Output port contract')
        table=[c[active]['table'][2*c['anchor']['table'][a]+b] for a in (0,1) for b in (0,1)]
        require(table==f['expected_table'],'Output continuity violated')
        rows.append(dict(tick=tick,members=sorted(members),ready=sorted(ready),output_owner=active,
                         exclusive_port_owners={k:f['collective'] for k in sorted(members)},table=table))
    require(members=={'anchor','spare'} and active=='spare','Incomplete handover')
    return rows

def verify(envelope):
    f=fixture(); require=M.require
    require(M.exact(envelope,'id schema fixture_sha256 sources proposal') and envelope['schema']=='nsr.collective_receipt_input/1','Envelope schema')
    require(envelope==seal(envelope['proposal']),'Receipt input or source pins changed')
    p=envelope['proposal']; s=f['session']
    require(M.exact(p,'schema request_id organism manifest_sha256 collective scope execution_status worlds')
            and p['schema']=='nsr.collective_plan/1' and p['execution_status']=='blocked'
            and p['scope']==f['scope'] and p['collective']==f['collective']
            and p['request_id']==f['request']['request_id']
            and all(p[k]==s[k] for k in ('organism','manifest_sha256')),'Proposal binding')
    require(type(p['worlds']) is list and len(p['worlds'])==len(f['worlds']),'World count')
    results=[]
    for w,r in zip(f['worlds'],p['worlds']):
        require(r['world']==w['id'],'World binding')
        status=r['status']; expected=f['predictions'][w['id']]
        require(status==expected,'Preregistered prediction mismatch')
        if status=='candidate_schedule':
            require(M.exact(r,'world status events'),'Candidate fields')
            trace=replay(f,w,r['events'])
            results.append(dict(world=w['id'],status='verified_reference_handover',trace=trace,
                                released=['old'],checked_rows=len(trace)*4))
        elif status=='resource_conflict':
            require(M.exact(r,'world status port owner reason') and r['port']=='spare' and r['owner']==w['spare_owner']
                    and w['spare_owner'] is not None and w['permission']=='granted' and r['reason']=='exclusive_port_already_committed','Bad conflict witness')
            results.append(r)
        else:
            permission,reason={'authority_obligation':('unknown','recruit_permission_unknown'),
                               'authority_denied':('denied','recruit_permission_denied')}[status]
            require(M.exact(r,'world status reason') and w['permission']==permission and r['reason']==reason,'Bad authority witness')
            results.append(r)
    return dict(schema='nsr.collective_verification/1',input_id=envelope['id'],scope=f['scope'],
                physical_status='unknown',execution_status='blocked',review_status='unreviewed',
                actor='human_directed_development_assistant',worlds=results)
