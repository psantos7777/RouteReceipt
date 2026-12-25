"""Offline RouteReceipt demo. All calls, targets and duty windows are fictional."""
import hashlib, json, os, subprocess, sys, tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parent
IMAGE=ROOT/'route.v5'
PIN='37bd459be3aa39d5e64e3d640e4d1d3f3b71af2903612c73c740f695babcbcfb'
STATE='sha256-ad9c9c2c3ac44d0009a78b7fb7c28c4aeeee8f5f9a9706e3ee7eccc5ed047888'
NAMES=('clock','calendar','shift','queue')
BIN=ROOT/'node_modules'/'.bin'
def check(cond,msg):
    if not cond:raise ValueError(msg)

def route(at,language,online,rules):
    trace=[]
    def use(name):
        trace.append(name)
        return rules[name]
    clock=use('clock')
    dt=datetime.fromisoformat(at.replace('Z','+00:00'))
    if dt.utcoffset() is None:return clock['unknown'],trace
    dt=dt.astimezone(ZoneInfo(clock['zone']))
    iso=dt.date().isoformat()
    cal=use('calendar')
    if not cal['first']<=iso<=cal['last']:return cal['unknown'],trace
    if iso in cal['closed']:return cal['target'],trace
    shift=use('shift')
    minute=dt.hour*60+dt.minute
    day=dt.weekday()
    if day in shift['day_days'] and shift['day'][0]<=minute<shift['day'][1]:
        desk='day'
    elif ((minute>=shift['night'][0] and day in shift['night_days']) or
          (minute<shift['night'][1] and (day-1)%7 in shift['night_days'])):
        desk='night'
    else:return shift['off'],trace
    q=use('queue')
    if language not in q['skills']:return q['no_skill'],trace
    if online is None:return q['no_snapshot'],trace
    for choice in (desk+'-'+language, q['reserve']):
        if choice in online:return choice,trace
    return q['empty'],trace

def cases(rules):
    # Two events one second apart exercise the exception across a carried shift.
    before='2026-12-25T02:59:59Z'
    after='2026-12-25T03:00:00Z'
    day='2026-12-23T12:00:00Z'
    jobs=[
      ('before midnight',before,'pt',['night-pt'],'night-pt'),
      ('holiday wins',after,'pt',['night-pt'],'CALLBACK'),
      ('same instant, local','2026-12-25T00:00:00-03:00','pt',None,'CALLBACK'),
      ('no offset','2026-12-24T22:30:00','pt',None,'ASK_TIME'),
      ('outside calendar','2026-12-29T15:00:00Z','pt',[],'REVIEW_CALENDAR'),
      ('inherited duty','2026-12-23T04:59:59Z','en',['night-en'],'night-en'),
      ('end excluded','2026-12-23T05:00:00Z','en',['night-en'],'CALLBACK'),
      ('reserve',day,'pt',['day-en','bilingual'],'bilingual'),
      ('exact before reserve',day,'pt',['day-pt','bilingual'],'day-pt'),
      ('missing snapshot',day,'en',None,'CHECK_QUEUE'),
      ('empty snapshot',day,'en',[],'CALLBACK'),
      ('wrong language',day,'en',['day-pt'],'CALLBACK'),
      ('unknown skill',day,'es',['bilingual'],'ASK_LANGUAGE'),
      ('Sunday has no shift','2026-12-28T04:00:00Z','pt',['night-pt'],'CALLBACK'),
      ('day closes','2026-12-23T20:00:00Z','pt',['day-pt'],'CALLBACK')]
    results=[]
    for label,at,lang,online,want in jobs:
        got,used=route(at,lang,online,rules)
        check(got==want,label)
        results.append(dict(case=label,instant=at,language=lang,online=online,decision=got,evidence=used))
    check(results[1]['evidence']==['clock','calendar'],'holiday must short circuit')
    alternate=dict(rules,calendar=dict(rules['calendar'],closed=[]))
    check(route(after,'pt',['night-pt'],alternate)[0]=='night-pt','holiday counterfactual')
    return results

def validate(receipt,name,hit):
    check(receipt['query']=='lantern'+name,'wrong lookup')
    check(receipt['match']=='all' and receipt['hitCount']==1,'ambiguous lookup')
    check(receipt['returned'][0]['objectId']==hit['objectId'],'cited a different object')
    check(hit['stateRoot']==STATE,'different edition')

def replay(tmp,save):
    def binary(name):
        return str(BIN/name) if (BIN/name).exists() else name
    def cli(*args):
        result=subprocess.run([binary('knolo'),*args],cwd=tmp,capture_output=True,text=True,timeout=25)
        if result.returncode: raise RuntimeError(result.stderr or result.stdout)
        return json.loads(result.stdout)
    check(hashlib.sha256(IMAGE.read_bytes()).hexdigest()==PIN,'different image')
    v=cli('verify',IMAGE)
    check(v['verified'] and v['stateRoot']==STATE,'image verification failed')
    config=tmp/'reader.json'
    cli('mount','add','sha256:'+PIN,'--path',IMAGE,'--policy',ROOT/'policy.json',
        '--config',config,'--agent','receiver','--id','files','--audit-dir',tmp/'audit')
    dest=ROOT/'proof'
    if save:dest.mkdir(exist_ok=False)
    rules,logs,receipts,hits={},{},{},{}
    with subprocess.Popen([binary('knolo-mcp'),'--config',config],cwd=tmp,
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
        def call(i,method,params):
            msg=dict(jsonrpc='2.0',method=method,params=params)
            if i:msg['id']=i
            print(json.dumps(msg),file=proc.stdin,flush=True)
            if i:
                reply=json.loads(proc.stdout.readline())
                check(reply.get('id')==i and 'result' in reply,'MCP failure')
                return reply['result']
        try:
            call(1,'initialize',dict(protocolVersion='2025-11-25',capabilities={},clientInfo=dict(name='route-receipt',version='1.0')))
            call(0,'notifications/initialized',{})
            for i,name in enumerate(NAMES,2):
                q='lantern'+name
                result=call(i,'tools/call',dict(name='knolo_search',arguments=dict(query=q,limit=2)))
                found=json.loads(result['content'][0]['text'])['hits']
                check(len(found)==1 and found[0]['match']=='all',q)
                hit=hits[name]=found[0]
                local=(ROOT/'files'/(name+'.md')).read_text().strip()
                check(local in hit['excerpt'],'source does not equal retrieved evidence: '+name)
                destfile=dest/(name+'.json')
                if save:
                    cli('receipt','export',hit['receiptId'],'--config',config,'--out',destfile,'--redact')
                summary=cli('receipt','verify',destfile,'--pack',IMAGE)
                citation=cli('receipt','cite',destfile,'--pack',IMAGE)
                check(summary['ok'] and summary['integrity']=='record-and-replay' and summary['decision']=='allow',name)
                check(citation['pack']['byteSha256']==PIN and citation['pack']['stateRoot']==STATE,'pin mismatch')
                receipt=receipts[name]=json.loads(destfile.read_text())['receipt']
                validate(receipt,name,hit)
                logs[name]=dict(verify=summary,cite=citation,object=hit['objectId'])
                rules[name]=json.loads(local.split('DATA ')[1])
        finally:
            proc.stdin.close()
            proc.wait(timeout=6)
    try:validate(receipts['shift'],'calendar',hits['calendar'])
    except ValueError as exc:check(str(exc)=='wrong lookup','unexpected rejection')
    else:raise RuntimeError('a valid but irrelevant receipt was accepted')
    report={'proofs':logs,'calls':cases(rules),'alternate_without_closure':'night-pt','unrelated_valid_receipt':'rejected'}
    proof=dest/'results.json'
    if save:proof.write_text(json.dumps(report,indent=2)+'\n')
    else:check(report==json.loads(proof.read_text()),'replay changed')
    print('PASS | 4 verified receipts | 15 routes | holiday counterfactual | citation swap rejected')
    for item in report['calls'][:2]:print(item['instant'],item['decision'],'+'.join(item['evidence']))

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as temp:
        os.environ['HOME']=temp
        replay(Path(temp),sys.argv[1:]==['--record'])
