# GitHub 활동 수치를 모아 README의 STATS 구역을 새로 씀
# 1. 가입일부터 1년 단위로 기여 수 합산 → 2. PR 수는 검색 API로 셈 → 3. README 표 교체
import json, os, re, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

USER = os.environ.get("GH_USER", "torong2")
TOKEN = os.environ["GITHUB_TOKEN"]
HEAD = {"Authorization": f"Bearer {TOKEN}", "User-Agent": "profile-stats"}


def call(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None, headers=HEAD)
    with urllib.request.urlopen(req) as res:
        return json.load(res)


def graphql(query, **variables):
    data = call("https://api.github.com/graphql", {"query": query, "variables": variables})
    if "errors" in data:
        raise SystemExit(data["errors"])
    return data["data"]


def search_count(q):
    url = "https://api.github.com/search/issues?per_page=1&q=" + urllib.parse.quote(q)
    return call(url)["total_count"]


created = graphql('query($u:String!){user(login:$u){createdAt}}', u=USER)["user"]["createdAt"]
start = datetime.fromisoformat(created.replace("Z", "+00:00"))
now = datetime.now(timezone.utc)

# contributionsCollection은 한 번에 1년까지만 조회돼서 구간을 나눠 더함
totals = {"commits": 0, "issues": 0, "reviews": 0}
q = '''query($u:String!,$f:DateTime!,$t:DateTime!){user(login:$u){contributionsCollection(from:$f,to:$t){
  totalCommitContributions totalIssueContributions totalPullRequestReviewContributions}}}'''
cur = start
while cur < now:
    end = min(cur + timedelta(days=365), now)
    c = graphql(q, u=USER, f=cur.isoformat(), t=end.isoformat())["user"]["contributionsCollection"]
    totals["commits"] += c["totalCommitContributions"]
    totals["issues"] += c["totalIssueContributions"]
    totals["reviews"] += c["totalPullRequestReviewContributions"]
    cur = end

prs = search_count(f"author:{USER} type:pr")
merged = search_count(f"author:{USER} type:pr is:merged")
reviewed = search_count(f"reviewed-by:{USER} type:pr -author:{USER}")

kst = now.astimezone(timezone(timedelta(hours=9))).strftime("%Y-%m-%d")
cells = [("커밋", totals["commits"]), ("올린 PR", prs), ("병합된 PR", merged),
         ("리뷰한 PR", reviewed), ("이슈", totals["issues"])]
table = "\n".join([
    '<table align="center"><tr>',
    *[f'<td align="center"><b>{n:,}</b><br/><sub>{label}</sub></td>' for label, n in cells],
    "</tr></table>",
    "",
    f'<p align="center"><sub>{kst} 기준, 공개 저장소 활동을 매일 자동으로 집계함</sub></p>',
])

path = os.path.join(os.path.dirname(__file__), "..", "README.md")
readme = open(path, encoding="utf-8").read()
new = re.sub(r"(<!-- STATS:START -->).*?(<!-- STATS:END -->)", lambda m: m.group(1) + "\n" + table + "\n" + m.group(2), readme, flags=re.S)
# 날짜만 바뀐 날은 커밋이 생기지 않게 수치가 같으면 그대로 둠
if re.findall(r"<b>([\d,]+)</b>", new) == re.findall(r"<b>([\d,]+)</b>", readme):
    print("변경 없음")
else:
    open(path, "w", encoding="utf-8").write(new)
    print("갱신:", cells)
