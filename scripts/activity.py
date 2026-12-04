import datetime, json, math, os, random, sys, urllib.request
from xml.sax.saxutils import escape
USER = os.environ.get("GH_USER", "mabdullahab614-alt")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
os.makedirs(OUT, exist_ok=True)
CREAM, INK, CORAL, MUTED = "#F4EFE6", "#141414", "#FF5A36", "#8A8378"
SERIF = "Georgia,'Times New Roman',serif"
SANS = "'Helvetica Neue',Helvetica,Arial,sans-serif"
LIVE_PROJECTS = 29
EXCLUDE = {USER.lower()}
WEEKS = 52
def gql(query, variables):
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {os.environ['GH_TOKEN']}", "Content-Type": "application/json"})
    resp = json.load(urllib.request.urlopen(req))
    if not resp.get("data"):
        sys.exit("GitHub API error: " + json.dumps(resp)[:700])
    return resp["data"]
def bucket(dates, now):
    wk = [0] * WEEKS
    for d in dates:
        t = datetime.datetime.strptime(d, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
        i = (now - t).days // 7
        if 0 <= i < WEEKS:
            wk[WEEKS - 1 - i] += 1
    return wk
def fetch_live():
    now = datetime.datetime.now(datetime.timezone.utc)
    since = (now - datetime.timedelta(weeks=WEEKS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    uid = gql("query($l:String!){user(login:$l){id}}", {"l": USER})["user"]["id"]
    q = """query($l:String!,$since:GitTimestamp!,$uid:ID!,$after:String){user(login:$l){
      repositories(first:50,after:$after,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false){
        totalCount pageInfo{hasNextPage endCursor}
        nodes{name defaultBranchRef{target{... on Commit{history(since:$since,first:100,author:{id:$uid}){
          pageInfo{hasNextPage endCursor} nodes{committedDate}}}}}}}}}"""
    qh = """query($l:String!,$n:String!,$since:GitTimestamp!,$uid:ID!,$after:String){repository(owner:$l,name:$n){
      defaultBranchRef{target{... on Commit{history(since:$since,first:100,after:$after,author:{id:$uid}){
        pageInfo{hasNextPage endCursor} nodes{committedDate}}}}}}}"""
    dates, total_repos, after = [], 0, None
    while True:
        r = gql(q, {"l": USER, "since": since, "uid": uid, "after": after})["user"]["repositories"]
        total_repos = r["totalCount"]
        for n in r["nodes"]:
            if n["name"].lower() in EXCLUDE or not n.get("defaultBranchRef"):
                continue
            h = (n["defaultBranchRef"].get("target") or {}).get("history")
            if not h:
                continue
            dates += [x["committedDate"] for x in h["nodes"]]
            cur = h["pageInfo"]
            while cur["hasNextPage"]:
                h2 = gql(qh, {"l": USER, "n": n["name"], "since": since, "uid": uid, "after": cur["endCursor"]})["repository"]["defaultBranchRef"]["target"]["history"]
                dates += [x["committedDate"] for x in h2["nodes"]]
                cur = h2["pageInfo"]
        if not r["pageInfo"]["hasNextPage"]:
            break
        after = r["pageInfo"]["endCursor"]
    return dict(weeks=bucket(dates, now), repos=total_repos)
def fetch_demo():
    r = random.Random(7)
    return dict(weeks=[0 if r.random() > .25 + .6 * w / 52 else r.randint(1, 30) for w in range(WEEKS)], repos=40)
def activity(d):
    wk = d["weeks"]
    mx = max(wk) or 1
    stats = [(str(LIVE_PROJECTS), "LIVE PROJECTS"), (str(d["repos"]), "PUBLIC REPOS"),
             (f'{sum(wk):,}', "COMMITS / YEAR"), (str(sum(1 for c in wk if c)), "ACTIVE WEEKS")]
    top = "".join(
        f'<text x="{48 + i * 205}" y="76" font-family="{SERIF}" font-size="46" font-weight="700" fill="{CREAM}">{escape(v)}</text>'
        f'<text x="{50 + i * 205}" y="100" font-family="{SANS}" font-size="11" font-weight="700" letter-spacing="2" fill="{MUTED}">{l}</text>'
        for i, (v, l) in enumerate(stats))
    bars, bw, gap, base = "", 9.2, 6.2, 212
    for i, c in enumerate(wk):
        h = 4 if not c else 8 + 62 * math.sqrt(c / mx)
        col = MUTED if not c else (CREAM if i == len(wk) - 1 else CORAL)
        op = .35 if not c else 1
        bars += (f'<rect x="{48 + i * (bw + gap):.1f}" y="{base - h:.1f}" width="{bw}" height="{h:.1f}" rx="3" '
                 f'fill="{col}" opacity="{op}"/>')
    body = (f'<rect width="860" height="268" rx="22" fill="{INK}"/>{top}{bars}'
            f'<text x="48" y="248" font-family="{SANS}" font-size="11" letter-spacing="1.5" fill="{MUTED}">'
            f'LAST 52 WEEKS  ·  COMMITS TO PUBLIC PROJECT REPOS  ·  UPDATED AUTOMATICALLY FROM GITHUB</text>')
    s = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 860 268" width="860" height="268">{body}</svg>'
    open(os.path.join(OUT, "activity.svg"), "w", encoding="utf-8").write(s)
    print("wrote activity.svg", len(s) // 1024, "KB | commits", sum(wk), "| active weeks", sum(1 for c in wk if c))
if __name__ == "__main__":
    demo = "--demo" in sys.argv or "GH_TOKEN" not in os.environ
    activity(fetch_demo() if demo else fetch_live())
