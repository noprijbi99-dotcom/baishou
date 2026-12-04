#!/usr/bin/env python3
"""Patch existing BAISHOU pages for the Fairness Attestation launch:

All 9 pages (index, leaderboard, fairness, roadmap, vote, reputation,
discovery, perks, launch):
  - topnav + footer: add Attest link after the Launch link
  - tabbar: add tab 016 Attest after the Launch tab
  - i18n: nav.attest / tab.attest in EN + ZH dicts

Every replacement is asserted to occur exactly the expected number of
times; the script fails loudly instead of half-patching.
"""
import re

PAGES_DIR = "/home/hatch/workspace/baishou-pages"
PAGES = ["index.html", "leaderboard.html", "fairness.html", "roadmap.html",
         "vote.html", "reputation.html", "discovery.html", "perks.html",
         "launch.html"]

def load(name):
    return open(PAGES_DIR + "/" + name, encoding="utf-8").read()

def save(name, text):
    open(PAGES_DIR + "/" + name, "w", encoding="utf-8").write(text)

def must_replace(text, old, new, count, label):
    found = text.count(old)
    assert found == count, f"{label}: expected {count} occurrence(s), found {found}"
    return text.replace(old, new)

def patch_nav(name, text):
    assert 'href="/attest"' not in text, f"{name}: attest link already present"
    # topnav + footer share the same launch-link markup (2 occurrences).
    pat = re.compile(r'(?P<ind>[ ]*)<a href="/launch" data-i18n="nav\.launch">Launch</a>')
    matches = pat.findall(text)
    assert len(matches) == 2, f"{name}: topnav/footer launch links = {len(matches)}, expected 2"
    text = pat.sub(
        lambda m: (m.group("ind") + '<a href="/launch" data-i18n="nav.launch">Launch</a>\n'
                   + m.group("ind") + '<a href="/attest" data-i18n="nav.attest">Attest</a>'),
        text)
    # tabbar launch tab (launch.html carries aria-current="page")
    tab_plain = '<a href="/launch"><span class="tab-no">015</span><span data-i18n="tab.launch">Launch</span></a>'
    tab_cur = '<a href="/launch" aria-current="page"><span class="tab-no">015</span><span data-i18n="tab.launch">Launch</span></a>'
    att_tab = '\n          <a href="/attest"><span class="tab-no">016</span><span data-i18n="tab.attest">Attest</span></a>'
    if text.count(tab_cur) == 1:
        text = text.replace(tab_cur, tab_cur + att_tab)
    elif text.count(tab_plain) == 1:
        text = text.replace(tab_plain, tab_plain + att_tab)
    else:
        raise AssertionError(f"{name}: tabbar launch tab not found exactly once")
    # i18n keys, inserted right after the tab.launch entry in each dict
    text = must_replace(text, '"tab.launch": "Launch"',
                        '"tab.launch": "Launch", "nav.attest": "Attest", "tab.attest": "Attest"',
                        1, f"{name} EN i18n")
    text = must_replace(text, '"tab.launch": "发射"',
                        '"tab.launch": "发射", "nav.attest": "证明", "tab.attest": "证明"',
                        1, f"{name} ZH i18n")
    return text

for name in PAGES:
    save(name, patch_nav(name, load(name)))
    print(f"nav patched: {name}")
print("ALL PATCHES DONE")
