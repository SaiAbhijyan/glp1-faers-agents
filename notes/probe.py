import json, time, os, sys, urllib.parse, urllib.request, urllib.error
RAW="raw"; LOG="raw/_request_log.jsonl"
n=0
def q(name, params, headers=False):
    global n
    url="https://api.fda.gov/drug/event.json?"+urllib.parse.urlencode(params, safe=':[]+"')
    n+=1
    req=urllib.request.Request(url, headers={"User-Agent":"probe/1.0"})
    status=None; hdrs={}
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            status=r.status; body=r.read(); hdrs=dict(r.headers)
    except urllib.error.HTTPError as e:
        status=e.code; body=e.read(); hdrs=dict(e.headers)
    with open(f"{RAW}/{name}.json","wb") as f: f.write(body)
    if headers:
        with open(f"{RAW}/{name}.headers.txt","w") as f:
            f.write("\n".join(f"{k}: {v}" for k,v in hdrs.items()))
    with open(LOG,"a") as f:
        f.write(json.dumps({"name":name,"url":url,"status":status})+"\n")
    try: j=json.loads(body)
    except Exception: j=None
    tot=None
    if j and "meta" in j: tot=j["meta"].get("results",{}).get("total")
    err=j.get("error") if isinstance(j,dict) else None
    print(f"[{n}] {name} status={status} total={tot} err={err}")
    time.sleep(0.35)
    return status, j, hdrs
