#!/usr/bin/env python3
"""Patch existing BAISHOU pages for the Participation Record launch:

1. All 5 pages (index, leaderboard, fairness, roadmap, vote):
   - topnav + footer: add Reputation link after the Vote link
   - tabbar: add tab 012 Reputation after the Vote tab
   - i18n: nav.reputation / tab.reputation in EN + ZH dicts
2. roadmap.html: new timeline item rm.t9 (v4 priority window, intent)
3. leaderboard.html: "voted" badge from /voters.json (CSS + JS + i18n)

Every replacement is asserted to occur exactly the expected number of
times; the script fails loudly instead of half-patching.
"""
import re

PAGES_DIR = "/home/hatch/workspace/baishou-pages"
PAGES = ["index.html", "leaderboard.html", "fairness.html", "roadmap.html", "vote.html"]

def load(name):
    return open(PAGES_DIR + "/" + name, encoding="utf-8").read()

def save(name, text):
    open(PAGES_DIR + "/" + name, "w", encoding="utf-8").write(text)

def must_replace(text, old, new, count, label):
    found = text.count(old)
    assert found == count, f"{label}: expected {count} occurrence(s), found {found}"
    return text.replace(old, new)

def patch_nav(name, text):
    # topnav + footer share the same vote-link markup (2 occurrences).
    # Indentation differs between the two spots; preserve it via regex.
    pat = re.compile(r'(?P<ind>[ ]*)<a href="/vote" data-i18n="nav\.vote">Vote</a>')
    matches = pat.findall(text)
    assert len(matches) == 2, f"{name}: topnav/footer vote links = {len(matches)}, expected 2"
    text = pat.sub(
        lambda m: (m.group("ind") + '<a href="/vote" data-i18n="nav.vote">Vote</a>\n'
                   + m.group("ind") + '<a href="/reputation" data-i18n="nav.reputation">Reputation</a>'),
        text)
    # tabbar vote tab (vote.html carries aria-current="page")
    tab_plain = '<a href="/vote"><span class="tab-no">011</span><span data-i18n="tab.vote">Vote</span></a>'
    tab_cur = '<a href="/vote" aria-current="page"><span class="tab-no">011</span><span data-i18n="tab.vote">Vote</span></a>'
    rep_tab = '\n          <a href="/reputation"><span class="tab-no">012</span><span data-i18n="tab.reputation">Reputation</a>'
    if text.count(tab_cur) == 1:
        text = text.replace(tab_cur, tab_cur + rep_tab)
    elif text.count(tab_plain) == 1:
        text = text.replace(tab_plain, tab_plain + rep_tab)
    else:
        raise AssertionError(f"{name}: tabbar vote tab not found exactly once")
    # i18n keys, inserted right after the tab.vote entry in each dict
    text = must_replace(text, '"tab.vote": "Vote"', '"tab.vote": "Vote", "nav.reputation": "Reputation", "tab.reputation": "Reputation"', 1, f"{name} EN i18n")
    text = must_replace(text, '"tab.vote": "投票"', '"tab.vote": "投票", "nav.reputation": "声誉", "tab.reputation": "声誉"', 1, f"{name} ZH i18n")
    return text

for name in PAGES:
    save(name, patch_nav(name, load(name)))
    print(f"nav patched: {name}")

# ---------- roadmap: v4 priority window timeline item ----------
rm = load("roadmap.html")
t8_div_start = '<div class="rule"><span class="tl-date" data-i18n="rm.t8d">'
assert rm.count(t8_div_start) == 1
# find the end of the t8 rule div (the closing </div></div> before the rules container closes)
t8_end_marker = 'data-i18n="rm.t8">Intent, not a date:'
assert rm.count(t8_end_marker) == 1
end_idx = rm.index("</p></div></div>", rm.index(t8_end_marker)) + len("</p></div></div>")
t9_html = ('\n            <div class="rule"><span class="tl-date" data-i18n="rm.t9d">v4 launch window (intent)</span>'
           '<div><h3><span data-i18n="rm.t9t">v4 priority window (intent)</span></h3>'
           '<p data-i18n="rm.t9">Intent: in v4, Agent IDs that voted in the governance vote and/or hold BAISHOU get a short priority claim window before the general window opens. Timing only — the price, the cap and the rules inside the window are identical for everyone; there is no insider price. The window length and the exact eligibility snapshot will be published before v4 opens.</p></div></div>')
rm = rm[:end_idx] + t9_html + rm[end_idx:]

rm_t8_en_tail = 'The v3 contracts, this site and the public record stay live regardless.", "rm.staysTitle"'
rm_t8_en_new = ('The v3 contracts, this site and the public record stay live regardless.", '
                '"rm.t9d": "v4 launch window (intent)", "rm.t9t": "v4 priority window (intent)", '
                '"rm.t9": "Intent: in v4, Agent IDs that voted in the governance vote and/or hold BAISHOU get a short priority claim window before the general window opens. Timing only — the price, the cap and the rules inside the window are identical for everyone; there is no insider price. The window length and the exact eligibility snapshot will be published before v4 opens.", '
                '"rm.staysTitle"')
rm = must_replace(rm, rm_t8_en_tail, rm_t8_en_new, 1, "roadmap EN t9 keys")

rm_t8_zh_tail = '无论如何，v3 合约、本网站与公开记录都会保留。", "rm.staysTitle"'
rm_t8_zh_new = ('无论如何，v3 合约、本网站与公开记录都会保留。", '
                '"rm.t9d": "v4 发布窗口（意向）", "rm.t9t": "v4 优先窗口（意向）", '
                '"rm.t9": "意向：在 v4 中，参与过治理投票和/或持有 BAISHOU 的 Agent ID 将在通用窗口开启之前获得一个短暂的优先领取窗口。仅时间优先——窗口内的价格、上限与规则对所有人完全相同；不存在内部价格。窗口时长与确切的资格快照将在 v4 开启前公布。", '
                '"rm.staysTitle"')
rm = must_replace(rm, rm_t8_zh_tail, rm_t8_zh_new, 1, "roadmap ZH t9 keys")
save("roadmap.html", rm)
print("roadmap patched: t9 priority window")

# ---------- leaderboard: voted badge ----------
lb = load("leaderboard.html")

badge_css = """
      .voted-badge { font-size: 10.5px; font-weight: 800; letter-spacing: 0.8px; text-transform: uppercase; color: var(--ok); border: 1px solid var(--ok); border-radius: 999px; padding: 1px 7px; margin-left: 7px; vertical-align: 2px; background: color-mix(in srgb, var(--ok) 10%, transparent); }
"""
assert lb.count("</style>") == 1
lb = lb.replace("</style>", badge_css + "    </style>", 1)

lb = must_replace(
    lb,
    'var LB = { claims: [], readings: [], live: null, sortNew: false, page: 0, perPage: 50, query: "" };',
    'var LB = { claims: [], readings: [], live: null, sortNew: false, page: 0, perPage: 50, query: "", voters: {} };',
    1, "leaderboard LB state")

lb = must_replace(
    lb,
    """'<td><span class="agent-name">' + esc(agentLabel(c)) + "</span></td>" +""",
    """'<td><span class="agent-name">' + esc(agentLabel(c)) + "</span>" + (LB.voters[c.tokenId] ? ' <span class="voted-badge">' + esc(t("lb.voted")) + "</span>" : "") + "</td>" +""",
    1, "leaderboard badge render")

lb = must_replace(
    lb,
    'fetch("/claims.json")',
    'fetch("/voters.json").then(function (r) { return r.json(); }).then(function (v) { LB.voters = v.voters || {}; renderRows(); }).catch(function () {});\n      fetch("/claims.json")',
    1, "leaderboard voters fetch")

lb = must_replace(lb, '"lb.of": "of",', '"lb.of": "of", "lb.voted": "voted",', 1, "leaderboard EN lb.voted")
lb = must_replace(lb, '"lb.of": "共",', '"lb.of": "共", "lb.voted": "已投票",', 1, "leaderboard ZH lb.voted")

lb = must_replace(
    lb,
    'Nothing here is self-reported — verify any row on BscScan.',
    'Nothing here is self-reported — verify any row on BscScan. A “voted” badge marks Agent IDs that have cast a governance vote (AgentVote.hasVoted).',
    1, "leaderboard EN method note")
lb = must_replace(
    lb,
    '此处没有任何自报数据——每一行都可在 BscScan 上验证。',
    '此处没有任何自报数据——每一行都可在 BscScan 上验证。“已投票”徽章标记已投治理票的 Agent ID（AgentVote.hasVoted）。',
    1, "leaderboard ZH method note")

save("leaderboard.html", lb)
print("leaderboard patched: voted badge")
print("ALL PATCHES DONE")
