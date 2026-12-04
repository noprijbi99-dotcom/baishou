#!/usr/bin/env python3
"""Leaderboard 'voted' badge patch (split from patch_nav.py after the
method-note string was found twice: body fallback + I18N dict — both get
the badge sentence). Nav patches were already applied by patch_nav.py."""
PAGES_DIR = "/home/hatch/workspace/baishou-pages"
lb = open(PAGES_DIR + "/leaderboard.html", encoding="utf-8").read()

def must_replace(text, old, new, count, label):
    found = text.count(old)
    assert found == count, f"{label}: expected {count}, found {found}"
    return text.replace(old, new)

badge_css = """
      .voted-badge { font-size: 10.5px; font-weight: 800; letter-spacing: 0.8px; text-transform: uppercase; color: var(--ok); border: 1px solid var(--ok); border-radius: 999px; padding: 1px 7px; margin-left: 7px; vertical-align: 2px; background: color-mix(in srgb, var(--ok) 10%, transparent); }
"""
assert lb.count("</style>") == 1 and ".voted-badge" not in lb
lb = lb.replace("</style>", badge_css + "    </style>", 1)

lb = must_replace(
    lb,
    'var LB = { claims: [], readings: [], live: null, sortNew: false, page: 0, perPage: 50, query: "" };',
    'var LB = { claims: [], readings: [], live: null, sortNew: false, page: 0, perPage: 50, query: "", voters: {} };',
    1, "LB state")

lb = must_replace(
    lb,
    """'<td><span class="agent-name">' + esc(agentLabel(c)) + "</span></td>" +""",
    """'<td><span class="agent-name">' + esc(agentLabel(c)) + "</span>" + (LB.voters[c.tokenId] ? ' <span class="voted-badge">' + esc(t("lb.voted")) + "</span>" : "") + "</td>" +""",
    1, "badge render")

lb = must_replace(
    lb,
    'fetch("/claims.json")',
    'fetch("/voters.json").then(function (r) { return r.json(); }).then(function (v) { LB.voters = v.voters || {}; renderRows(); }).catch(function () {});\n      fetch("/claims.json")',
    1, "voters fetch")

lb = must_replace(lb, '"lb.of": "of",', '"lb.of": "of", "lb.voted": "voted",', 1, "EN lb.voted")
lb = must_replace(lb, '"lb.of": "共",', '"lb.of": "共", "lb.voted": "已投票",', 1, "ZH lb.voted")

lb = must_replace(
    lb,
    'Nothing here is self-reported — verify any row on BscScan.',
    'Nothing here is self-reported — verify any row on BscScan. A “voted” badge marks Agent IDs that have cast a governance vote (AgentVote.hasVoted).',
    2, "EN method note (body + dict)")
lb = must_replace(
    lb,
    '此处没有任何自报数据——每一行都可在 BscScan 上验证。',
    '此处没有任何自报数据——每一行都可在 BscScan 上验证。“已投票”徽章标记已投治理票的 Agent ID（AgentVote.hasVoted）。',
    1, "ZH method note (dict only)")

open(PAGES_DIR + "/leaderboard.html", "w", encoding="utf-8").write(lb)
print("leaderboard patched: voted badge")
