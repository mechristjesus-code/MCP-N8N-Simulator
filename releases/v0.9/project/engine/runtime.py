"""Deterministic, offline-first DAG runtime with explicit multi-input semantics."""
from __future__ import annotations
import json, time, uuid
from collections import defaultdict, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / 'storage' / 'executions' / 'history.jsonl'

class WorkflowError(ValueError): pass

def validate(wf):
    errors=[]
    if not isinstance(wf,dict): return {'valid':False,'errors':['workflow must be an object']}
    nodes=wf.get('nodes'); edges=wf.get('connections',{})
    if not isinstance(nodes,list) or not nodes: return {'valid':False,'errors':['nodes must be a non-empty list']}
    ids=[n.get('id') for n in nodes if isinstance(n,dict)]
    if len(ids)!=len(nodes): errors.append('each node must be an object with an id')
    if len(ids)!=len(set(ids)): errors.append('node IDs must be unique')
    known=set(ids)
    if wf.get('start') not in known: errors.append('start must reference an existing node')
    if not isinstance(edges,dict): errors.append('connections must be an object'); edges={}
    for src, outs in edges.items():
        if src not in known: errors.append(f'unknown connection source: {src}')
        if not isinstance(outs,list): errors.append(f'connections for {src} must be a list'); continue
        for item in outs:
            dst=item.get('to') if isinstance(item,dict) else item
            if dst not in known: errors.append(f'unknown connection destination: {dst}')
    for n in nodes:
        if not isinstance(n,dict): continue
        if n.get('type') not in {'trigger','set','if','switch','merge','collect','filter','split','http_mock','mcp_tool','fail','noop'}:
            errors.append(f"unsupported node type: {n.get('type')}")
        retry=n.get('retry',{})
        if not isinstance(retry,dict) or not isinstance(retry.get('max_attempts',1),int) or not 1<=retry.get('max_attempts',1)<=5:
            errors.append(f"invalid retry policy on {n.get('id')}")
    return {'valid':not errors,'errors':errors}

def _edges(wf, node, branch=None):
    out=[]
    for item in wf.get('connections',{}).get(node,[]):
        if isinstance(item,dict):
            if item.get('branch') in (None,branch): out.append(item.get('to'))
        elif branch is None or branch=='default': out.append(item)
    return out

def _execute(node, inputs, mode):
    typ=node['type']; p=node.get('params',{})
    value=inputs[-1] if len(inputs)==1 else inputs
    if typ=='trigger': return p.get('payload',{})
    if typ=='set':
        base=dict(value) if isinstance(value,dict) else {'value':value}
        base.update(p.get('values',{})); return base
    if typ=='if':
        actual=value.get(p.get('key')) if isinstance(value,dict) else None
        op=p.get('operator','equals'); expected=p.get('value')
        if op=='equals': matched=actual==expected
        elif op=='not_equals': matched=actual!=expected
        elif op=='truthy': matched=bool(actual)
        elif op=='exists': matched=actual is not None
        elif op=='greater_than':
            if not isinstance(actual,(int,float)) or not isinstance(expected,(int,float)): raise WorkflowError('greater_than requires numeric operands')
            matched=actual>expected
        else: raise WorkflowError(f'unsupported IF operator: {op}')
        return {'branch':'true' if matched else 'false','value':actual}
    if typ=='switch':
        actual=value.get(p.get('key')) if isinstance(value,dict) else None
        for case in p.get('cases',[]):
            if actual==case.get('value'): return {'branch':str(case.get('branch','case')),'value':actual}
        return {'branch':str(p.get('default','default')),'value':actual}
    if typ=='merge':
        # Explicitly receive all inbound values as a list; no implicit last-writer-wins.
        return {'items':inputs,'mode':p.get('mode','append')}
    if typ=='collect': return {'items':inputs}
    if typ=='filter':
        items=value if isinstance(value,list) else value.get(p.get('field','items'),[]) if isinstance(value,dict) else []
        return [x for x in items if isinstance(x,dict) and bool(x.get(p.get('key')))==bool(p.get('truthy',True))]
    if typ=='split':
        items=value if isinstance(value,list) else value.get(p.get('field','items'),[]) if isinstance(value,dict) else []
        if not isinstance(items,list): raise WorkflowError('split expects an array')
        return {'items':items,'count':len(items)}
    if typ=='http_mock': return {'simulated':True,'status':p.get('status',200),'body':p.get('response',{}),'network_used':False}
    if typ=='mcp_tool':
        if mode!='simulation': raise WorkflowError('live MCP execution requires the separately approved v0.8 MCP bridge; this runtime does not invoke it')
        return {'simulated':True,'server':p.get('server'),'tool':p.get('tool'),'network_used':False}
    if typ=='fail': raise WorkflowError(p.get('message','intentional failure'))
    return value

def run(wf, mode='simulation', input_data=None, max_steps=500):
    valid=validate(wf)
    if not valid['valid']: return {'status':'invalid','errors':valid['errors']}
    run_id=str(uuid.uuid4()); nodes={n['id']:n for n in wf['nodes']}; start=wf['start']
    inbound=defaultdict(list); parents=defaultdict(set)
    for src, outs in wf.get('connections',{}).items():
        for edge in outs:
            dst=edge.get('to') if isinstance(edge,dict) else edge
            inbound[dst].append(src); parents[dst].add(src)
    queue=deque([(start, input_data if input_data is not None else nodes[start].get('params',{}).get('payload',{}))])
    outputs={}; trace=[]; status='completed'; steps=0; scheduled=set()
    while queue:
        nid, supplied=queue.popleft()
        if nid in outputs: continue
        if nid!=start and parents[nid]:
            if not all(parent in outputs for parent in parents[nid]):
                queue.append((nid,supplied))
                if all(parent in scheduled for parent in parents[nid]):
                    status='blocked'; trace.append({'node':nid,'state':'waiting_for_inputs'}); break
                continue
            ins=[outputs[p] for p in inbound[nid]]
        else: ins=[supplied]
        steps+=1
        if steps>max_steps: status='step_limit_reached'; break
        n=nodes[nid]; attempts=n.get('retry',{}).get('max_attempts',1); err=None
        for attempt in range(1,attempts+1):
            try: out=_execute(n,ins,mode); err=None; break
            except Exception as exc:
                err=str(exc)
                if attempt<attempts: time.sleep(min(float(n.get('retry',{}).get('delay_seconds',0)),2))
        if err:
            trace.append({'node':nid,'state':'failed','attempts':attempts,'error':err}); status='failed'; break
        outputs[nid]=out; scheduled.add(nid)
        trace.append({'node':nid,'state':'completed','attempts':attempt})
        branch=out.get('branch') if isinstance(out,dict) else None
        for dst in _edges(wf,nid,branch): queue.append((dst,out))
    result={'run_id':run_id,'status':status,'mode':mode,'steps':steps,'outputs':outputs,'trace':trace}
    HISTORY.parent.mkdir(parents=True,exist_ok=True)
    with HISTORY.open('a',encoding='utf-8') as f: f.write(json.dumps(result,ensure_ascii=False)+'\\n')
    return result

def history(limit=50):
    if not HISTORY.exists(): return []
    rows=[]
    for line in HISTORY.read_text(encoding='utf-8').splitlines()[-max(1,min(limit,1000)):]:
        try: rows.append(json.loads(line))
        except json.JSONDecodeError: continue
    return rows
