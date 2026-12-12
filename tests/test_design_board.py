"""진척판 디자인(D-117)의 새 부품: 계단 칸, 줄 카드, 큰 숫자 칸, 색 이름.

| 무엇 | 보는 것 |
| --- | --- |
| 계단 칸 | 칸마다의 인원과 실적 합계가 엔진의 조직별 진척(pm.org_progress)의 합계 줄과 같다. 시작 전 창은 숫자 없이 '시작 전' 이다 |
| 명단 연결 | 계단 칸의 숫자를 누르면 명단이 열리고 인원이 그 숫자와 같다. 누른 칸에 표시가 붙고 거르기 칩의 수가 엔진 값이다 |
| 한 단계 내려가기 | 조직 줄 카드를 누르면 그 조직의 화면이 열리고 줄의 최종 달성 인원이 내려간 화면의 최종 달성 칸과 같다 |
| 금액 (D-17) | 관리자의 조직별 보기, 명단, 사람 줄, 개인 화면, 팀원 현황 어디에도 시상 금액과 보상 글이 없다. 메인 관리자에게는 있다 |
| 사람 줄과 개인 화면 | 사람 줄의 합산 실적과 달별 값, 개인 화면의 달별 막대 값이 엔진의 사람별 결과와 같다. 상태 알약은 엔진 판정을 따른다 |
| 업적 화면 | 기간별 업적의 큰 숫자가 엔진 값이고 아래 조직 줄을 누르면 그 조직으로 내려간다. 조직 비교의 줄도 한 단계 내려간다 |
| 색과 글자 | app.css 와 템플릿에 색 값을 직접 적지 않는다. 쓰는 색 이름은 밝은 화면과 어두운 화면에 모두 있다. 바깥 글꼴과 스크립트가 없다. 보조 글자는 14픽셀 이상이다 |

휴대폰 폭의 가로 넘침과 누르는 칸의 크기는 브라우저로 확인한다(docs/12_디자인.md 7장).
자료는 run_demo 의 샘플을 임시 폴더에 새로 만든다. 실패 메시지에는 사람 이름과 금액을 넣지 않는다.
"""
import html as html_lib
import os
import pathlib
import re
import shutil
import tempfile
from datetime import date
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from app import db
from app.engine import promotion as pm
from app.engine import results as rs
from app.web import auth, deps
from app.web.routes import promo as routes_promo

PW = "board-pass-1234"
TOKEN = re.compile(r'name="csrf_token" value="([^"]+)"')
ETERNAL = "hq:직할본부 > branch:이터널"
BOOM, DBT = "흥국화재 BOOM-UP", "DB생명 여행시상"
WEB = pathlib.Path(__file__).resolve().parents[1] / "app" / "web"
STEP = re.compile(r'<div class="step([^"]*)" data-step="(\w+)"([^>]*)>(.*?)</div>', re.S)
CNT = re.compile(r'<a class="cnt" href="([^"]+)" data-who="([^"]+)" data-row="([^"]*)">(\d+)명</a>')


class Client(TestClient):
    def __init__(self, app, db_path):
        super().__init__(app, follow_redirects=False)
        self.db_path = str(db_path)

    def request(self, *a, **kw):
        os.environ["APP_DB"] = self.db_path
        return super().request(*a, **kw)

    def post(self, url, data=None, **kw):
        if data is not None and "csrf_token" not in data:
            data = {**data, "csrf_token": TOKEN.search(self.get("/login").text).group(1)}
        return super().post(url, data=data, **kw)


@pytest.fixture(scope="module")
def env():
    import run_demo
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="designboard-"))
    keys = ("APP_DB", "CONNECT_DATA_DIR", "CONNECT_STATE_DIR", "APP_UPLOAD_DIR", "APP_BOARD_DIR")
    old = {k: os.environ.get(k) for k in keys}
    os.environ.update(CONNECT_DATA_DIR=str(tmp / "data"), CONNECT_STATE_DIR=str(tmp / "state"), APP_UPLOAD_DIR=str(tmp / "up"),
                      APP_BOARD_DIR=str(tmp / "board"))
    path = tmp / "sample.db"
    run_demo.main(path, tmp / "raw")
    con = db.connect(path)
    con.execute("UPDATE user_account SET password_hash=?, must_change_password=0, failed_count=0, locked_until=NULL", (auth.hash_password(PW),))
    con.commit()
    from app.web.main import app
    yield {"tmp": tmp, "db": path, "app": app, "con": con}
    con.close()
    for k, v in old.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    shutil.rmtree(tmp, ignore_errors=True)


def login(env, login_id):
    c = Client(env["app"], env["db"])
    r = c.post("/login", data={"login_id": login_id, "password": PW})
    assert r.status_code == 303, (login_id, r.status_code)
    return c


def _promo(con, name):
    return con.execute("SELECT promo_id FROM promotion WHERE name=?", (name,)).fetchone()[0]


def _head(con, bonbu="H본부"):
    return con.execute("""SELECT u.login_id FROM org_manager m JOIN org_unit o ON o.org_id=m.org_id JOIN user_account u ON u.agent_id=m.agent_id
                          WHERE o.path_key=?""", (f"{ETERNAL} > center:{bonbu}",)).fetchone()[0]


def _main(html):
    return html.split("<main", 1)[-1].split("</main>", 1)[0]


def _steps(html):
    """{칸 열쇠: {cls, attrs, body, n}}. n 은 큰 숫자의 인원이고 시작 전이나 값이 없는 칸은 None 이다."""
    out = {}
    for cls, key, attrs, body in STEP.findall(html):
        m = re.search(r'<span class="num">(?:<a class="cnt"[^>]*>)?(\d+)명', body)
        out[key] = {"cls": cls, "attrs": attrs, "body": body, "n": int(m.group(1)) if m else None}
    return out


# ================================================================ 계단 칸
@pytest.mark.parametrize("who", ["admin", "head"])
def test_steps_carry_engine_totals(env, who):
    """계단 칸의 인원과 실적 합계는 엔진이 낸 합계 줄(data.total)을 옮긴 것이다. 화면에서 세지 않는다."""
    con = env["con"]
    c = login(env, "admin" if who == "admin" else _head(con))
    checked = 0
    for name in (BOOM, DBT, "삼성화재 드림+"):
        r = c.get(f"/promo/progress?view=org&p={_promo(con, name)}")
        assert r.status_code == 200, name
        cols, tot = r.context["phases"], r.context["data"]["total"]
        steps = _steps(_main(r.text))
        assert list(steps) == [x["key"] for x in cols], name                     # 칸의 순서는 엔진이 정한 칸 순서다
        assert f'data-steps="{len(cols)}"' in r.text
        main_cols = [x for x in cols if x["group"] == "main"]
        for col, ph in zip(main_cols, tot["phases"]):
            st = steps[col["key"]]
            if ph["state"] == "future":
                assert st["n"] is None and "idle" in st["cls"] and "시작 전" in st["body"] and "<a " not in st["body"], (name, col["key"])
                continue
            want = ph["n_chain"] if col.get("chain") else ph["n_met"]
            assert st["n"] == want, (name, col["key"])
            assert f'data-step-amt="{int(ph["value_sum"])}"' in st["attrs"], (name, col["key"])
            assert ("진행 중" in st["body"]) is (ph["state"] == "open"), (name, col["key"])
            checked += 1
        if "sum" in steps:
            assert steps["sum"]["n"] == tot["n_sum"] and f'data-total-sum="{tot["n_sum"]}"' in steps["sum"]["attrs"], name
            assert f'data-step-amt="{int(tot["sum_value"])}"' in steps["sum"]["attrs"], name
        fin = steps["final"]
        assert fin["n"] == tot["n_achieved"] and "final" in fin["cls"] and f'data-total-achieved="{tot["n_achieved"]}"' in fin["attrs"], name
        assert f'data-total-missed="{tot["n_missed"]}"' in fin["body"] and f"무효 {tot['n_lost']}명 · 진행 중 {tot['n_open']}명" in fin["body"], name
        assert f'data-total-value="{int(tot["value"])}"' in r.text, name
    assert checked >= 4


def test_final_step_matches_engine_people(env):
    """최종 달성 칸의 숫자는 엔진의 사람별 결과에서 달성한 사람 수와 같다. 화면 문맥이 아니라 엔진을 따로 불러 견준다."""
    con = env["con"]
    c = login(env, "admin")
    for name in (BOOM, DBT):
        pid = _promo(con, name)
        r = c.get(f"/promo/progress?view=org&p={pid}")
        p = pm._load(con, pid)
        ids = [a for (a,) in con.execute("""SELECT a.agent_id FROM agent a JOIN agent_org_history h ON h.agent_id=a.agent_id JOIN org_unit o ON o.org_id=h.org_id
                                            WHERE a.status='active' AND (o.path_key=? OR o.path_key LIKE ?)""", (ETERNAL, ETERNAL + " > %"))]
        res = pm.progress(con, p, sorted(set(ids)), date.fromisoformat(r.context["ref"]))
        scope = {a for x in r.context["data"]["rows"] for a in x["agent_ids"]}
        assert scope and scope <= set(res)
        got = sum(1 for a in scope if pm.is_achieved(p, res[a]))
        assert _steps(_main(r.text))["final"]["n"] == got, name


# ================================================================ 명단 연결
@pytest.mark.parametrize("who", ["admin", "head"])
def test_step_numbers_open_matching_rosters(env, who):
    con = env["con"]
    c = login(env, "admin" if who == "admin" else _head(con))
    pid = _promo(con, BOOM)
    r = c.get(f"/promo/progress?view=org&p={pid}")
    tot = r.context["data"]["total"]
    steps = _steps(_main(r.text))
    links = [x for st in steps.values() for x in CNT.findall(st["body"])]
    assert {k for _h, k, _r, _n in links} >= {"w1", "t1", "sum", "final", "missed"} and all(row == "all" for _h, _k, row, _n in links)
    for href, key, _row, n in links:
        page = c.get(href.replace("&amp;", "&"))
        roster = page.context["roster"]
        assert page.status_code == 200 and roster["n"] == int(n) == sum(len(g["people"]) for g in roster["groups"]), key
        body = _main(page.text)
        assert body.count('data-roster-agent="') == int(n), key                # 사람마다 줄 카드 하나
        on = [k for k, st in _steps(body).items() if " on" in st["cls"]]
        assert on == [key if not key.startswith("t") else "w" + key[1:]] or key == "missed", key     # 누른 칸에 표시가 붙는다
    # 거르기 칩의 수는 엔진의 합계 줄이다. 칩을 누르면 같은 명단 주소로 간다
    chips = dict(re.findall(r'data-chip="(\w+)">[^<]*<span>(\d+)</span>', _main(r.text)))
    assert chips["target"] == str(tot["n_target"]) and chips["final"] == str(tot["n_achieved"]) and chips["missed"] == str(tot["n_missed"])
    assert chips["sum"] == str(tot["n_sum"]) and chips["active"] == str(tot["n_active"]) and chips["inactive"] == str(tot["n_inactive"])
    one = c.get(f"/promo/progress?view=org&p={pid}&who=missed&row=all")
    assert one.context["roster"]["n"] == tot["n_missed"] and 'data-chip="missed"' in one.text
    assert re.search(r'<a class="on" href="[^"]+" data-chip="missed">', one.text)


# ================================================================ 한 단계 내려가기
def test_org_row_cards_go_one_level_down(env):
    con = env["con"]
    c = login(env, "admin")
    pid = _promo(con, BOOM)
    top = c.get(f"/promo/progress?view=org&p={pid}")
    rows = top.context["data"]["rows"]
    cards = re.findall(r'<a class="row" href="([^"]+)" data-org-card="([^"]+)">(.*?)</a>', _main(top.text), re.S)
    cards = [(h, html_lib.unescape(k), b) for h, k, b in cards]
    assert [k for _h, k, _b in cards] == [x["path_key"] for x in rows] and f'data-org-cards="{len(rows)}"' in top.text
    assert sum(x["n_achieved"] for x in rows) == top.context["data"]["total"]["n_achieved"]
    for (href, key, body), x in zip(cards, rows):
        assert f'data-card-final="{x["n_achieved"]}">최종 {x["n_achieved"]}명' in body and f"<small>{x['n_target']}명</small>" in body
        assert href.replace("&amp;", "&") == x["href"]
        down = c.get(x["href"])
        assert down.status_code == 200 and down.context["org"]["path_key"] == key
        assert _steps(_main(down.text))["final"]["n"] == x["n_achieved"], "줄의 최종 달성이 내려간 화면의 최종 달성 칸과 같다"
        if not x["direct"]:
            assert [k["path_key"] for k in down.context["crumbs"]][-1] == key and 'id="people"' in down.text
            kids = [k for k in down.context["data"]["rows"] if not k["direct"]]
            assert kids and {k["level_ko"] for k in kids} == {"지점"}
    # 관리자는 자기 본부에서 시작하고 줄 카드는 범위 안 조직뿐이다
    head = login(env, _head(con))
    mine = head.get(f"/promo/progress?view=org&p={pid}")
    keys = [html_lib.unescape(k) for k in re.findall(r'data-org-card="([^"]+)"', mine.text)]
    assert keys and all(k.startswith(f"{ETERNAL} > center:H본부") for k in keys)


# ================================================================ 금액 (D-17)
def test_manager_sees_no_award_amount_on_any_board_screen(env):
    con = env["con"]
    admin, head = login(env, "admin"), login(env, _head(con))
    hq = quote(f"{ETERNAL} > center:H본부")
    for name in (BOOM, DBT):
        pid = _promo(con, name)
        p = pm._load(con, pid)
        base = f"/promo/progress?view=org&p={pid}&org={hq}"
        top = admin.get(base)
        people = top.context["people"]
        rewards = {x["r"]["reward"] for x in people if x["r"].get("reward")}
        assert rewards, name                                                   # 샘플에 보상 글이 있는 사람이 있어야 뜻이 있다
        some = next(x for x in people if x["r"].get("reward"))
        urls = [base, f"{base}&who=final&row=all", f"{base}&f=met", f"{base}&person={some['agent_id']}", f"/promo/progress?p={pid}"]
        for url in urls:
            mine, full = head.get(url), admin.get(url)
            assert mine.status_code == 200 and full.status_code == 200, url
            body = _main(mine.text).split("data-versions=", 1)[0]              # 판 이력은 프로모션의 공개 보상 이름이라 사람별 값이 아니다
            assert "예상 시상" not in body and "확정 시상" not in body and 'data-person-award="1"' not in body, (name, urls.index(url))
            assert not any(rw in body for rw in rewards), (name, urls.index(url))
            assert mine.context["show_amount"] is False
        assert "amounts" not in head.get(base).context["data"] and "amounts" in top.context["data"]
        assert "예상 시상" in _main(admin.get(base).text) and 'data-person-award="1"' in admin.get(urls[3]).text
        assert any(rw in _main(admin.get(urls[4]).text) for rw in rewards)
        assert p["name"] == name


# ================================================================ 사람 줄과 개인 화면
def test_people_rows_and_person_bars_carry_engine_values(env):
    con = env["con"]
    c = login(env, _head(con))
    pid = _promo(con, BOOM)
    p = pm._load(con, pid)
    page = c.get(f"/promo/progress?view=org&p={pid}&org={quote(ETERNAL + ' > center:H본부')}")
    people = page.context["people"]
    ref = date.fromisoformat(page.context["ref"])
    res = pm.progress(con, p, [x["agent_id"] for x in people], ref)
    body = _main(page.text)
    for x in people:
        mine = res[x["agent_id"]]
        row = re.search(rf'<a class="row" data-agent="{x["code"]}" data-total="(-?\d+)" href="([^"]+)" data-person="{x["agent_id"]}">(.*?)</a>', body, re.S)
        assert row and int(row.group(1)) == int(mine["value"]), "사람 줄의 합산 실적"
        shown = {int(s): int(v) for s, v in re.findall(r'data-month="(\d+)" data-value="(-?\d+)"', row.group(3))}
        assert shown == {w["seq"]: int(w["value"]) for w in mine["windows"] if w["state"] != "upcoming"}
        st = routes_promo.final_status(p, mine)
        kind = routes_promo.person_kind(p, mine, st)
        assert f'data-status="{st}">{routes_promo.KIND_KO[kind][0]}<' in row.group(3)
        person = c.get(row.group(2).replace("&amp;", "&"))
        text = _main(person.text)
        assert person.status_code == 200 and f'data-person-total="{int(mine["value"])}"' in text
        got = {int(s): int(v) for s, v in re.findall(r'<div class="month" data-month="(\d+)" data-value="(-?\d+)"', text)}
        assert got == shown and f'data-person-status="{st}">{routes_promo.KIND_KO[kind][0]}<' in text
        assert f'data-person-months="{len(mine["windows"])}"' in text and 'data-person-paths="either"' in text
    # 상태 알약의 뜻. 엔진 판정을 읽기만 한다
    either, both = {"combine_rule": "either"}, {"combine_rule": "both"}
    cut = {"value": 10, "paths": {"each": {"broken": True}}}
    assert routes_promo.person_kind(either, cut, "open") == "sum" and routes_promo.person_kind(both, cut, "open") == "chain"
    assert routes_promo.person_kind(either, {"value": 0}, "open") == "none" and routes_promo.person_kind(either, {"value": 10}, "open") == "chain"
    assert [routes_promo.person_kind(either, cut, s) for s in ("met", "miss", "not_target")] == ["met", "miss", "not_target"]
    assert [routes_promo.KIND_KO[k][1] for k in ("met", "chain", "sum", "none")] == ["good", "blue", "warn", ""]     # 초록, 파랑, 주황, 회색


# ================================================================ 업적 화면
def test_perf_period_big_numbers_and_child_rows(env):
    con = env["con"]
    c = login(env, "admin")
    r = c.get("/perf/period")
    s, kids = r.context["s"], r.context["kids"]
    body = _main(r.text)
    assert f'data-col="premium">{int(s["total"]["converted_premium"]):,}원</div>' in body                     # 정확한 값은 큰 숫자 아래에
    assert f'data-col="net">{s["total"]["net_count"]:g}<small>건</small>' in body and f'{s["active"]}<small>명 / {s["people"]}명</small>' in body
    assert body.count('<div class="kpi">') == 3
    assert kids and kids["parent"] == "이터널총괄본부" and sorted(x["title"] for x in kids["rows"]) == sorted(["해온본부", "금탑본부", "H본부", "피닉스본부"])
    ym = r.context["ym"]
    cmp_rows = {x["org_id"]: x for x in rs.org_compare(con, ym, org_ids={o for (o,) in con.execute("SELECT org_id FROM org_unit")}, level="center")["rows"]}
    cards = re.findall(r'<a class="row" href="([^"]+)" data-org-card="(\d+)">(.*?)</a>', body, re.S)
    assert [int(k) for _h, k, _b in cards] == [x["org_id"] for x in kids["rows"]]
    for href, key, card in cards:
        want = cmp_rows[int(key)]
        assert f'{deps.short_won(want["converted_premium"] or 0)}<small>{want["net_count"]:g}건 · 가동 {want["active"]}명</small>' in card
        down = c.get(href.replace("&amp;", "&"))
        assert down.status_code == 200 and down.context["sel"]["org_id"] == int(key)
        assert down.context["s"]["total"]["converted_premium"] == pytest.approx(want["converted_premium"] or 0)      # 줄의 값이 내려간 화면의 큰 숫자다
        sub = down.context["kids"]
        assert sub is None or all(x["level_ko"] == "지점" for x in sub["rows"])
    # 설계사는 본인 범위라 아래 조직 줄이 없다. 관리자는 맡은 조직의 아래만 본다
    fc = con.execute("""SELECT u.login_id FROM agent a JOIN user_account u ON u.agent_id=a.agent_id WHERE a.job_type='fc' AND a.status='active'
                        AND a.agent_id NOT IN (SELECT agent_id FROM org_manager) ORDER BY a.agent_id LIMIT 1""").fetchone()[0]
    me = login(env, fc).get("/perf/period")
    assert me.status_code == 200 and me.context["kids"] is None and "data-org-card" not in me.text
    head = login(env, _head(con)).get("/perf/period")
    assert head.context["kids"] and {x["level_ko"] for x in head.context["kids"]["rows"]} == {"지점"}
    other = con.execute("SELECT org_id FROM org_unit WHERE path_key=?", (f"{ETERNAL} > center:금탑본부",)).fetchone()[0]
    assert login(env, _head(con)).get(f"/perf/period?org={other}").status_code == 403


def test_perf_org_compare_rows_go_down(env):
    c = login(env, "admin")
    r = c.get("/perf/org-compare?level=center")
    rows = r.context["c"]["rows"]
    links = re.findall(r'<tr data-org="(\d+)"[^>]*>.*?<a class="go" href="([^"]+)"', _main(r.text), re.S)
    assert [int(k) for k, _h in links] == [x["org_id"] for x in rows] and rows
    tot = r.context["c"]["total"]
    assert f'data-col="premium">{int(tot["converted_premium"]):,}원</div>' in r.text and _main(r.text).count('<div class="kpi">') == 3
    for (key, href), x in zip(links, rows):
        down = c.get(href.replace("&amp;", "&"))
        assert down.status_code == 200, x["level"]
        if x["has_kids"]:
            assert "/perf/org-compare" in href and down.context["parent"] == int(key)
        else:
            assert href.startswith("/perf/period") and down.context["sel"]["org_id"] == int(key)
    leaf = c.get("/perf/org-compare?level=team")
    assert all(not x["has_kids"] for x in leaf.context["c"]["rows"]) and 'href="/perf/period?' in leaf.text


def test_short_amount_filter_matches_board_text():
    f = deps.templates.env.filters["manwon"]
    assert [f(v) for v in (None, 0, 9_999, 10_000, 399_999, 17_309_000, 252_000_000, -25_000)] == \
        ["-", "0원", "9,999원", "1만원", "39.9만원", "1,730만원", "25,200만원", "-2.5만원"]
    assert routes_promo.amount_text(399_999, {"metric": "converted_premium"}) == deps.short_won(399_999)        # 줄이는 규칙은 한 곳이다


# ================================================================ 색과 글자
def _css():
    return (WEB / "static" / "app.css").read_text(encoding="utf-8")


def _tokens(block):
    return dict(re.findall(r"(--[a-z0-9-]+):([^;}]+)", block))


def test_css_colours_live_only_in_tokens():
    css = re.sub(r"/\*.*?\*/", "", _css(), flags=re.S)
    light = re.search(r":root\{(.*?)\}", css, re.S).group(1)
    dark = re.search(r"@media \(prefers-color-scheme:dark\)\{:root\{(.*?)\}\}", css, re.S).group(1)
    lt, dk = _tokens(light), _tokens(dark)
    colours = {k for k, v in lt.items() if re.match(r"#|rgba?\(", v.strip())}
    assert {"--bg", "--surface", "--sunk", "--ink", "--mute", "--line", "--accent", "--accent-soft", "--ok", "--ok-soft", "--warn", "--warn-soft",
            "--off", "--off-soft", "--bad", "--bad-soft", "--on-accent"} <= colours
    assert colours - {"--paper"} <= set(dk), sorted(colours - set(dk))            # 어두운 화면에도 같은 이름이 있다. 종이색만 그대로다
    rest = css.replace(light, "").replace(dark, "")
    bodies = " ".join(re.findall(r"\{([^{}]*)\}", rest))                           # 선언만 본다. 선택자의 #이름 은 색이 아니다
    assert not re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", bodies), "색 값은 :root 에만 적는다"
    used = set(re.findall(r"var\((--[a-z0-9-]+)", css))
    assert used - {"--d", "--p", "--bar"} <= set(lt), sorted(used - set(lt))
    assert "url(" not in css and "@import" not in css and "http" not in css       # 바깥 글꼴과 그림을 받지 않는다


def test_templates_use_colour_names_and_no_outside_assets():
    css = _css()
    names = set(re.findall(r"(--[a-z0-9-]+):", css))
    for f in sorted((WEB / "templates").glob("*.html")) + [WEB / "static" / "offline.html"]:
        src = f.read_text(encoding="utf-8")
        styles = " ".join(re.findall(r'style="([^"]*)"', src))
        assert not re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", styles), f.name
        assert set(re.findall(r"var\((--[a-z0-9-]+)", src)) <= names, f.name
        assert not re.findall(r'(?:src|href)="https?://', src), f.name            # 바깥 주소를 박아 두지 않는다
        assert "fonts.googleapis" not in src and "@font-face" not in src, f.name


def test_text_sizes_follow_the_board_scale():
    css = re.sub(r"/\*.*?\*/", "", _css(), flags=re.S)
    root = _tokens(re.search(r":root\{(.*?)\}", css, re.S).group(1))
    px = lambda k: float(root[k].replace("px", ""))
    assert px("--t-body") >= 16 and px("--t-callout") >= 16 and px("--t-sub") >= 14 and px("--t-foot") >= 14 and px("--t-cap") >= 14
    assert px("--t-pill") >= 13 and root["--r"].strip() == "16px"
    small = [(sel.strip()[-40:], v) for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css) for v in re.findall(r"font-size:(\d+(?:\.\d+)?)px", body) if float(v) < 12]
    assert not small, small
    # 진척판 부품의 누르는 곳은 48픽셀 이상이다
    rules = {" ".join(s.split()): b for sel, b in re.findall(r"([^{}]+)\{([^{}]*)\}", css) for s in sel.split(",")}
    for sel in (".rows > .row", "table.cards tr", ".seg a", ".step .of a.cnt", "details.more > summary", ".crumbs a"):
        m = re.search(r"min-height:(\d+)px", rules[sel])
        assert m and int(m.group(1)) >= 48, sel
