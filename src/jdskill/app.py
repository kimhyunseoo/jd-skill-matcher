"""M7 Streamlit 화면. 실행: 프로젝트 루트, venv. 모델이 없으면 config.yaml deploy.model_url 에서 받는다 (D-025)

    streamlit run src/jdskill/app.py

원문 공고는 보여주지 않는다 (D-007, D-018): 추출 역량 + 출처 링크만.
"""
from __future__ import annotations

import html
import json
import sys
import time
from pathlib import Path

import altair as alt
import streamlit as st
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from jdskill.matching import Profile, frequency, guess_fields, norm, posting_readiness, roadmap  # noqa: E402
from jdskill.config import has_secret  # noqa: E402
from jdskill.recommend import profile_from_text, recommend_projects  # noqa: E402

st.set_page_config(page_title="JD 역량 매칭", page_icon="🎯", layout="wide")

COLORS = {"SKILL": "#4F46E5", "CERT": "#059669", "EXP": "#D97706"}
LABEL_KO = {"SKILL": "기술", "CERT": "자격", "EXP": "경력"}
ADVICE = {"SKILL": "프로젝트로 채울 수 있어요", "CERT": "시험 일정을 확인하세요", "EXP": "프로젝트로는 못 채워요"}
OK, GAP = "#10B981", "#CBD5E1"

st.markdown("""
<style>
.block-container {padding-top: 2rem; max-width: 1250px;}
h1, h2, h3 {letter-spacing: -0.02em;}
.hero {background: linear-gradient(120deg, #4F46E5 0%, #7C3AED 55%, #DB2777 100%); color: white;
       border-radius: 20px; padding: 28px 32px; margin-bottom: 22px; box-shadow: 0 10px 30px rgba(79,70,229,.25);}
.hero .eyebrow {font-size: .85rem; opacity: .85; letter-spacing: .04em;}
.hero .title {font-size: 1.9rem; font-weight: 800; margin: 6px 0 10px;}
.hero .sub {font-size: 1.05rem; opacity: .95; line-height: 1.6;}
.hero b {background: rgba(255,255,255,.18); padding: 2px 8px; border-radius: 8px;}
.cards {display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 22px;}
.card {background: white; border: 1px solid #EEF0F4; border-radius: 16px; padding: 18px 20px; box-shadow: 0 2px 10px rgba(15,23,42,.04);}
.card .k {color: #64748B; font-size: .85rem;}
.card .v {font-size: 1.9rem; font-weight: 800; color: #0F172A; margin-top: 2px;}
.card .v small {font-size: .95rem; color: #94A3B8; font-weight: 600;}
.bar {height: 8px; background: #EEF2F7; border-radius: 99px; margin-top: 10px; overflow: hidden;}
.bar > div {height: 100%; border-radius: 99px; background: linear-gradient(90deg,#4F46E5,#DB2777);}
.gap {display: flex; align-items: center; gap: 12px; background: white; border: 1px solid #EEF0F4;
      border-radius: 14px; padding: 12px 14px; margin-bottom: 9px;}
.gap .rank {width: 30px; height: 30px; border-radius: 10px; background: #F1F5F9; color: #334155;
            display: flex; align-items: center; justify-content: center; font-weight: 800; flex-shrink: 0;}
.gap .name {font-weight: 700; color: #0F172A;}
.gap .meta {color: #64748B; font-size: .82rem;}
.chip {display: inline-block; font-size: .72rem; font-weight: 700; padding: 2px 8px; border-radius: 99px; margin-left: 6px;}
.chips span {display: inline-block; padding: 5px 11px; border-radius: 99px; margin: 3px 4px 3px 0; font-size: .85rem; font-weight: 600;}
.ent {padding: 2px 6px; border-radius: 6px; font-weight: 600;}
.ent sub {font-size: .62em; font-weight: 700; margin-left: 3px;}
.line {font-size: 1.05rem; padding: 8px 0; border-bottom: 1px dashed #EEF0F4;}
.proj {background: white; border: 1px solid #E0E7FF; border-left: 5px solid #4F46E5; border-radius: 14px; padding: 16px 18px; margin-bottom: 12px;}
.proj .t {font-weight: 800; font-size: 1.05rem; color: #1E1B4B;}
.proj .s {color: #334155; margin: 6px 0 8px; line-height: 1.55;}
.proj ol {margin: 0 0 6px 18px; color: #475569; font-size: .92rem;}
.proj .d {font-size: .88rem; color: #4338CA; font-weight: 600;}
.stTabs [data-baseweb="tab-list"] {gap: 6px;}
.stTabs [data-baseweb="tab"] {background: #F8FAFC; border-radius: 10px 10px 0 0; padding: 8px 16px;}
.stTabs [aria-selected="true"] {background: #EEF2FF;}
</style>
""", unsafe_allow_html=True)


PROC, DEPLOY = ROOT / "data" / "processed", ROOT / "data" / "deploy"


def _rows(name: str) -> list[dict]:
    """로컬은 data/processed, 배포는 원문 없는 data/deploy (D-025)."""
    f = PROC / name if (PROC / name).exists() else DEPLOY / name
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]


@st.cache_data
def load_posts() -> list[dict]:
    return _rows("extracted.jsonl")


@st.cache_data
def load_sents() -> tuple[dict[str, str], dict[str, str]]:
    """문장 ID → (원문 또는 OR 표시), (qual=필수 / pref=우대). D-024"""
    if (PROC / "sentences.jsonl").exists():
        rows = _rows("sentences.jsonl")
        return {r["sent_id"]: r["text"] for r in rows}, {r["sent_id"]: r.get("field", "qual") for r in rows}
    rows = _rows("sent_meta.jsonl")  # 배포: 원문 대신 OR 여부만 → requirement_groups 가 같은 결과를 낸다
    return ({r["sent_id"]: "또는" if r["or"] else "" for r in rows},
            {r["sent_id"]: r["field"] for r in rows})


@st.cache_resource
def load_model():
    from jdskill.ner.predict import NerModel
    return NerModel()


def default_profile() -> dict:
    for name in ("my_profile.yaml", "my_profile.example.yaml"):
        f = ROOT / "data" / name
        if f.exists():
            return yaml.safe_load(f.read_text(encoding="utf-8"))
    return {}


def chip(label: str) -> str:
    c = COLORS[label]
    return f"<span class='chip' style='background:{c}1A;color:{c}'>{LABEL_KO[label]}</span>"


def highlight(text: str, spans: list[dict]) -> str:
    out, i = [], 0
    for s in sorted(spans, key=lambda x: x["start"]):
        c = COLORS[s["label"]]
        out += [html.escape(text[i:s["start"]]),
                f"<span class='ent' style='background:{c}1F;color:{c}'>{html.escape(text[s['start']:s['end']])}"
                f"<sub>{s['label']}</sub></span>"]
        i = s["end"]
    out.append(html.escape(text[i:]))
    return "".join(out)


def card(k: str, v: str, sub: str = "", pct: float | None = None) -> str:
    bar = f"<div class='bar'><div style='width:{pct:.0f}%'></div></div>" if pct is not None else ""
    return f"<div class='card'><div class='k'>{k}</div><div class='v'>{v} <small>{sub}</small></div>{bar}</div>"


def project_cards(projects: list[dict]) -> None:
    cols = st.columns(len(projects) or 1, gap="medium")
    for col, pj in zip(cols, projects):
        with col:
            covers = "".join(f"<span class='chip' style='background:#EEF2FF;color:#4338CA;margin:0 4px 4px 0'>+ {html.escape(c)}</span>" for c in pj["covers"])
            uses = "".join(f"<span class='chip' style='background:{OK}1A;color:#047857;margin:0 4px 4px 0'>✓ {html.escape(c)}</span>" for c in pj["uses_existing"])
            steps = "".join(f"<li>{html.escape(x)}</li>" for x in pj["steps"])
            st.markdown(f"<div class='proj'><div class='t'>{html.escape(pj['title'])}</div>"
                        f"<div style='margin-top:6px'>{covers}{uses}</div>"
                        f"<div class='s'>{html.escape(pj['summary'])}</div><ol>{steps}</ol>"
                        f"<div class='d'>🎁 {html.escape(pj['deliverable'])} · 약 {pj['days']}일</div></div>",
                        unsafe_allow_html=True)


# ---------------- 사이드바: 내 프로필 ----------------
d = default_profile()
ss = st.session_state
HAS_KEY = has_secret("OPENAI_API_KEY")
NO_KEY_MSG = "공개 배포판에서는 프로젝트 추천(OpenAI 호출)을 꺼 두었어요. 로컬에서 `.env`에 키를 넣으면 쓸 수 있어요."
ss.setdefault("skills_txt", ", ".join(d.get("skills", [])))
ss.setdefault("certs_txt", ", ".join(d.get("certs", [])))
ss.setdefault("years_val", float(d.get("years", 0)))


def merge(old: str, new: list[str], label: str) -> str:
    items = [x.strip() for x in old.split(",") if x.strip()]
    keys = {norm(x, label) for x in items}
    items += [n for n in new if norm(n, label) not in keys and not keys.add(norm(n, label))]
    return ", ".join(items)


with st.sidebar:
    st.markdown("### 👤 내 프로필")
    with st.expander("📎 포트폴리오에서 자동으로 가져오기", expanded=False):
        up = st.file_uploader("이력서·포트폴리오 (.html, .txt, .md)", type=["html", "htm", "txt", "md"])
        pf = st.text_area("또는 붙여넣기", height=120, placeholder="프로젝트 설명, 기술 스택, 자격증 등을 붙여넣으세요")
        if st.button("내 NER로 추출해서 채우기", use_container_width=True):
            src = (up.read().decode("utf-8", errors="ignore") if up else "") + "\n" + pf
            if src.strip():
                with st.spinner("포트폴리오 읽는 중…"):
                    got = profile_from_text(src, load_model())
                ss["skills_txt"] = merge(ss["skills_txt"], got["skills"], "SKILL")
                ss["certs_txt"] = merge(ss["certs_txt"], got["certs"], "CERT")
                ss["years_val"] = max(ss["years_val"], float(got["years"]))
                ss["imported"] = f"기술 {len(got['skills'])}개 · 자격 {len(got['certs'])}개 추출 (로컬, API 없음)"
                st.rerun()
        if ss.get("imported"):
            st.success(ss["imported"])
    role = st.text_input("희망 직무", d.get("target_role", "AI 엔지니어"))
    sector = st.segmented_control("공고 구분", ["사기업", "공기업", "전체"],
                                  default={"private": "사기업", "public": "공기업"}.get(d.get("sector", "private"), "전체")) or "사기업"
    years = st.number_input("경력 (년)", 0.0, 40.0, step=0.5, key="years_val")
    skills = st.text_area("보유 기술 (쉼표로 구분)", height=120, key="skills_txt")
    certs = st.text_area("자격증·어학 (쉼표로 구분)", height=68, key="certs_txt")
    with st.expander("세부 설정"):
        kw = st.text_input("공고 제목 키워드", "", help="예: AI, 데이터, 정보보안. 비우면 전체")
        top_n = st.slider("상위 역량 수", 10, 40, 20)
    st.caption("원문 공고는 싣지 않고, 추출 결과와 출처 링크만 보여줍니다.")

prof = Profile(years=years, skills=[s.strip() for s in skills.split(",") if s.strip()],
               certs=[c.strip() for c in certs.split(",") if c.strip()])

try:
    posts_all = load_posts()
    sent_text, sent_field = load_sents()
except FileNotFoundError:
    st.error("extracted.jsonl 이 없습니다. `python -m jdskill.extract` 후 `python scripts/build_deploy_data.py` 를 실행하세요.")
    st.stop()

sec_key = {"사기업": "private", "공기업": "public", "전체": None}[sector]
posts = [p for p in posts_all if (sec_key is None or p["sector"] == sec_key)
         and (not kw or any(k.strip().lower() in p["title"].lower() for k in kw.split(",")))
         and p["entities"]]

freq = frequency(posts, prof, sent_field) if posts else []
top = freq[:top_n]
reads = [posting_readiness(p, prof, sent_text) for p in posts]
pcts = [r["pct"] for r in reads if r["pct"] is not None]
avg = sum(pcts) / max(len(pcts), 1)
met_top = sum(r["충족"] for r in top)
gaps = [r for r in freq if not r["충족"]]
fillable = [g for g in gaps if g["라벨"] != "EXP"][:3]

# ---------------- 히어로: 결론 한 줄 ----------------
first = ", ".join(f"<b>{html.escape(g['역량'])}</b>" for g in fillable) or "없음"
st.markdown(f"""
<div class='hero'>
  <div class='eyebrow'>🎯 JD SKILL MATCHER · 직접 학습한 NER 모델로 분석</div>
  <div class='title'>{html.escape(role)} 공고 {len(posts)}개를 읽어봤어요</div>
  <div class='sub'>자주 요구되는 역량 {len(top)}개 중 <b>{met_top}개</b>를 이미 갖고 있어요.<br>
  지금 가장 먼저 채우면 좋은 것: {first}</div>
</div>""", unsafe_allow_html=True)

tab1, tab2, tab3, tab4 = st.tabs(["📊 내 준비도", "📄 공고별", "🔍 새 공고 분석", "🧪 모델 성능"])

# ---------------- 탭1: 준비도 ----------------
with tab1:
    if not posts:
        st.warning("조건에 맞는 공고가 없습니다.")
    else:
        best = sum(1 for p in pcts if p >= 60)
        st.markdown("<div class='cards'>" +
                    card("분석한 공고", f"{len(posts)}", "개") +
                    card(f"상위 {len(top)}개 역량 보유", f"{met_top}", f"/ {len(top)}", 100 * met_top / max(len(top), 1)) +
                    card("공고 평균 준비도", f"{avg:.0f}", "%", avg) +
                    card("준비도 60% 이상 공고", f"{best}", f"/ {len(pcts)}", 100 * best / max(len(pcts), 1)) +
                    "</div>", unsafe_allow_html=True)

        left, right = st.columns([3, 2], gap="large")
        with left:
            st.markdown(f"#### 자주 요구되는 역량 Top {len(top)}")
            st.caption("막대 = 가중 점수 (필수로 요구한 공고 1점 + 우대로 요구한 공고 0.5점)")
            data = [{"역량": r["역량"], "점수": r["점수"], "공고 수": r["공고 수"], "필수": r["필수"], "우대": r["우대"],
                     "상태": "보유" if r["충족"] else "부족", "종류": LABEL_KO[r["라벨"]]} for r in top]
            chart = (alt.Chart(alt.Data(values=data)).mark_bar(cornerRadiusEnd=6, height=16)
                     .encode(x=alt.X("점수:Q", title=None, axis=alt.Axis(grid=False)),
                             y=alt.Y("역량:N", sort="-x", title=None, axis=alt.Axis(labelFontSize=13, labelLimit=180)),
                             color=alt.Color("상태:N", scale=alt.Scale(domain=["보유", "부족"], range=[OK, GAP]),
                                             legend=alt.Legend(orient="top", title=None)),
                             tooltip=["역량:N", "종류:N", "점수:Q", "필수:Q", "우대:Q", "상태:N"])
                     .properties(height=26 * len(data) + 40)
                     .configure_view(strokeWidth=0))
            st.altair_chart(chart, use_container_width=True)
        with right:
            st.markdown("#### 준비 우선순위")
            st.caption("필수로 많이 요구되는데 아직 없는 역량 순서 (필수 1점 · 우대 0.5점)")
            for i, g in enumerate(gaps[:8], 1):
                st.markdown(f"<div class='gap'><div class='rank'>{i}</div><div><div class='name'>{html.escape(g['역량'])}{chip(g['라벨'])}</div>"
                            f"<div class='meta'>필수 {g['필수']} · 우대 {g['우대']}개 공고 · {ADVICE[g['라벨']]}</div></div></div>",
                            unsafe_allow_html=True)
            have = [r for r in top if r["충족"]]
            st.session_state["_have_top"] = have
            if have:
                st.markdown("#### 이미 갖춘 강점")
                st.markdown("<div class='chips'>" + "".join(
                    f"<span style='background:{OK}1A;color:#047857'>✓ {html.escape(r['역량'])}</span>" for r in have) + "</div>",
                    unsafe_allow_html=True)

        st.markdown("---")
        st.markdown("#### 💡 부족 역량을 채우는 프로젝트 추천")
        sk_gaps = [g for g in gaps if g["라벨"] == "SKILL"][:8]
        st.caption("빈도 높은 부족 기술을 2~4개씩 묶어, 보유 기술을 확장하는 프로젝트로 제안합니다 · "
                   "OpenAI에는 역량 이름만 보냅니다 · 경력(EXP)은 프로젝트로 채울 수 없어 제외")
        rec_key = (role, tuple(g["역량"] for g in sk_gaps), skills)
        if not HAS_KEY:
            st.info(NO_KEY_MSG)
        if st.button("✨ 프로젝트 추천 받기", type="primary", disabled=not HAS_KEY) and sk_gaps:
            with st.spinner("부족 역량을 묶어 프로젝트를 설계하는 중…"):
                try:
                    ss["rec"] = (rec_key, recommend_projects(sk_gaps, prof.skills, role))
                except RuntimeError as e:
                    st.error(str(e))
        if ss.get("rec") and ss["rec"][0] == rec_key:
            project_cards(ss["rec"][1])

# ---------------- 탭2: 공고별 ----------------
with tab2:
    rows = []
    for p, r in zip(posts, reads):
        rows.append({"준비도": r["pct"] or 0, "회사": p["org"], "공고": p["title"][:48], "충족": f"{r['met']}/{r['total']}",
                     "부족 역량": ", ".join(r["missing"][:6]), "출처": p["url"]})
    rows.sort(key=lambda x: -x["준비도"])
    st.markdown(f"#### 준비도 높은 공고부터 ({len(rows)}개)")
    st.dataframe(rows, hide_index=True, use_container_width=True, height=560,
                 column_config={"준비도": st.column_config.ProgressColumn("준비도", min_value=0, max_value=100, format="%.0f%%"),
                                "출처": st.column_config.LinkColumn("출처", display_text="원문 보기"),
                                "부족 역량": st.column_config.TextColumn("부족 역량", width="large")})

# ---------------- 탭3: 새 공고 ----------------
with tab3:
    st.markdown("#### 🎯 목표 공고 로드맵 · 가고 싶은 회사 공고를 붙여넣으세요")
    st.caption("내 NER이 로컬에서 읽고(API 없음) 필수 → 우대 순서로 무엇을 준비할지 알려줘요 · "
               "[자격요건]/[우대사항] 머리줄이나 '우대'가 들어간 줄로 필수·우대를 나눠요")
    c1, c2 = st.columns([1, 1], gap="large")
    with c1:
        text = st.text_area("지원자격·우대사항",
                            "[자격요건]\n• Python과 PyTorch로 딥러닝 모델을 직접 학습해 본 분\n• 관련 분야 경력 3년 이상\n"
                            "• Docker 또는 Kubernetes 운영 경험\n[우대사항]\n• LangGraph, LangChain 기반 에이전트 개발 경험\n"
                            "• 정보처리기사 자격증 소지자\n• TOEIC 700점 이상",
                            height=250, label_visibility="collapsed")
        go = st.button("✨ 로드맵 만들기", type="primary", use_container_width=True)
        st.markdown("".join(f"<span class='chip' style='background:{c}1A;color:{c};margin-right:6px'>{k} · {LABEL_KO[k]}</span>"
                            for k, c in COLORS.items()), unsafe_allow_html=True)
    if go and text.strip():
        lines = [l.strip(" •-·\t") for l in text.splitlines() if l.strip(" •-·\t")]
        fields = guess_fields(lines)
        t0 = time.perf_counter()
        preds = load_model().predict(lines)
        dt = time.perf_counter() - t0
        ss["target"] = {"lines": lines, "fields": fields, "preds": preds, "dt": dt}
    tg = ss.get("target")
    with c2:
        if tg:
            for l, f, p in zip(tg["lines"], tg["fields"], tg["preds"]):
                tag = ("<span class='chip' style='background:#FEF3C7;color:#B45309'>우대</span>" if f == "pref"
                       else "<span class='chip' style='background:#E0E7FF;color:#3730A3'>필수</span>")
                st.markdown(f"<div class='line'>{tag} {highlight(l, p)}</div>", unsafe_allow_html=True)
        else:
            st.info("왼쪽에 공고를 붙여넣고 [로드맵 만들기]를 눌러 보세요.")
    if tg:
        ents, sf, stx = [], {}, {}
        for i, (l, f, p) in enumerate(zip(tg["lines"], tg["fields"], tg["preds"])):
            sid = f"new#{i}"
            sf[sid], stx[sid] = f, l
            ents += [{**e, "sent_id": sid} for e in p]
        r = posting_readiness({"entities": ents}, prof, stx, sf)
        q, pr = r["qual"], r["pref"]
        st.markdown("<div class='cards' style='margin-top:18px'>" +
                    card("이 공고 준비도", f"{r['pct'] or 0:.0f}", "%", r["pct"] or 0) +
                    card("필수 충족", f"{q['met']}", f"/ {q['total']}", 100 * q["met"] / max(q["total"], 1)) +
                    card("우대 충족", f"{pr['met']}", f"/ {pr['total']}", 100 * pr["met"] / max(pr["total"], 1)) +
                    card("추론 시간", f"{tg['dt']:.2f}", "초") + "</div>", unsafe_allow_html=True)
        steps = roadmap(r, freq)
        if not steps:
            st.success("이 공고의 요구 역량을 모두 갖췄어요. 지원해 보세요!")
        else:
            if q["total"] and q["met"] < q["total"]:
                st.warning(f"필수 {q['total'] - q['met']}개가 비어 있어요. 우대보다 필수부터 채우세요.")
            st.markdown("#### 🗺️ 준비 로드맵")
            st.caption(f"단계 안에서는 다른 {sector} 공고 {len(posts)}개에서도 많이 요구되는 것부터 · 어디서나 쓸모 있는 것을 먼저")
            cols = st.columns(len(steps), gap="large")
            for col, stp in zip(cols, steps):
                with col:
                    st.markdown(f"**{stp['단계']}** · <span style='color:#64748B'>{stp['이유']}</span>", unsafe_allow_html=True)
                    for k, it in enumerate(stp["할 일"], 1):
                        market = f"다른 공고 {it['다른 공고']}개에서도 요구" if it["다른 공고"] else "이 회사에서만 보이는 요구"
                        st.markdown(f"<div class='gap'><div class='rank'>{k}</div><div><div class='name'>{html.escape(it['역량'])}{chip(it['라벨'])}</div>"
                                    f"<div class='meta'>{market} · {ADVICE[it['라벨']]}</div></div></div>", unsafe_allow_html=True)
            tg_gaps = [{"역량": it["역량"].split(" / ")[0], "라벨": it["라벨"], "공고 수": it["다른 공고"]}
                       for stp in steps for it in stp["할 일"] if it["라벨"] == "SKILL"]
            if tg_gaps:
                st.markdown("#### 💡 로드맵을 채우는 프로젝트")
                st.caption("필수 → 우대 순서의 부족 기술로 프로젝트를 묶어요 · OpenAI에는 역량 이름만 보냅니다")
                tkey = (role, tuple(g["역량"] for g in tg_gaps), skills)
                if not HAS_KEY:
                    st.info(NO_KEY_MSG)
                if st.button("✨ 이 공고용 프로젝트 추천", key="tg_rec", disabled=not HAS_KEY):
                    with st.spinner("로드맵 순서대로 프로젝트를 설계하는 중…"):
                        try:
                            ss["tg_rec_out"] = (tkey, recommend_projects(tg_gaps, prof.skills, role))
                        except RuntimeError as e:
                            st.error(str(e))
                if ss.get("tg_rec_out") and ss["tg_rec_out"][0] == tkey:
                    project_cards(ss["tg_rec_out"][1])

# ---------------- 탭4: 모델 성능 ----------------
with tab4:
    reps = sorted((ROOT / "reports").glob("eval_*.json"))
    if not reps:
        st.info("reports/ 에 평가 결과가 없습니다. `python eval/evaluate.py`")
    else:
        rows, latest = [], {}
        for f in reps:
            rep = json.loads(f.read_text(encoding="utf-8"))
            for name, info in rep["systems"].items():
                sc = info["scores"]
                label = "LLM teacher" if name == "llm" else ("내 NER + 후처리" if info.get("postprocess") else "내 NER")
                row = {"시스템": label, "전체 F1": sc["all"]["micro"]["f1-score"],
                       "공기업 F1": sc.get("public", {}).get("micro", {}).get("f1-score"),
                       "사기업 F1": sc.get("private", {}).get("micro", {}).get("f1-score"),
                       "문장/초": info.get("sent_per_sec"), "1,000문장당 $": info.get("cost_per_1k_usd"), "리포트": f.stem}
                rows.append(row)
                latest[label] = row
        ner = latest.get("내 NER + 후처리") or latest.get("내 NER")
        llm = latest.get("LLM teacher")
        if ner and llm:
            st.markdown("<div class='cards'>" +
                        card("내 NER F1", f"{ner['전체 F1']:.3f}", f"LLM {llm['전체 F1']:.3f}", 100 * ner["전체 F1"]) +
                        card("속도", f"{ner['문장/초'] / llm['문장/초']:.1f}", "배 빠름") +
                        card("비용", "0", "원 / 1,000문장") +
                        card("모델", "110M", "klue/roberta-base") + "</div>", unsafe_allow_html=True)
        chart_rows = [{"시스템": k, "F1": v["전체 F1"]} for k, v in latest.items()]
        st.altair_chart(alt.Chart(alt.Data(values=chart_rows)).mark_bar(cornerRadiusEnd=6, height=22)
                        .encode(x=alt.X("F1:Q", scale=alt.Scale(domain=[0, 1]), title="gold micro F1"),
                                y=alt.Y("시스템:N", sort="-x", title=None),
                                color=alt.Color("시스템:N", legend=None,
                                                scale=alt.Scale(range=["#94A3B8", "#4F46E5", "#A5B4FC"])))
                        .properties(height=150).configure_view(strokeWidth=0), use_container_width=True)
        st.dataframe(rows, hide_index=True, use_container_width=True)
        st.caption("gold 100문장(공기업 40 · 사기업 60) · seqeval 엔티티 단위 strict. LLM 점수는 gold 초안이 LLM 출력이라 유리할 수 있음 (D-019). 후처리 비교는 D-020.")
