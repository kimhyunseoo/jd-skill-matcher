"""F9 추천 (D-013, D-023).

1) profile_from_text: 포트폴리오·이력서 텍스트 → 내 NER 로 SKILL·CERT·경력 연수 추출 (로컬, API 없음)
2) recommend_projects: 부족 역량(빈도 높은 순) + 보유 기술 → OpenAI 가 보완 프로젝트 2~3개 제안
   외부로 보내는 것은 역량 이름 목록뿐이다 (포트폴리오 원문은 보내지 않음).
"""
from __future__ import annotations

import json
import re
from html.parser import HTMLParser

from .config import load_config, scrub, secret
from .matching import exp_years, norm

PROJECT_SCHEMA = {
    "type": "object",
    "properties": {
        "projects": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "covers": {"type": "array", "items": {"type": "string"}},
                    "uses_existing": {"type": "array", "items": {"type": "string"}},
                    "summary": {"type": "string"},
                    "steps": {"type": "array", "items": {"type": "string"}},
                    "deliverable": {"type": "string"},
                    "days": {"type": "integer"},
                },
                "required": ["title", "covers", "uses_existing", "summary", "steps", "deliverable", "days"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["projects"],
    "additionalProperties": False,
}


class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "head"}
    BLOCK = {"p", "div", "li", "br", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article", "span", "td", "dd", "dt"}

    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_to_text(raw: str) -> str:
    """HTML 포트폴리오 → 줄 단위 텍스트 (표준 라이브러리만 사용)."""
    p = _Text()
    p.feed(raw)
    text = "".join(p.out)
    # 클릭하면 뜨는 카드처럼 JS 데이터에만 있는 내용: <script> 안 문자열 중 사람이 쓴 문장만
    for js in re.findall(r"<script[^>]*>(.*?)</script>", raw, re.S | re.I):
        for lit in re.findall(r"([\"'`])((?:\\.|(?!\1).){6,400}?)\1", js, re.S):
            t = re.sub(r"<[^>]+>", " ", lit[1]).replace("\\n", "\n")
            if re.search(r"[가-힣]{2}|[A-Za-z]{3,}\s+[A-Za-z]{3,}", t) and not re.search(r"[{};=]|=>|function|querySelector|\.(js|css)\b", t):
                text += "\n" + t
    lines = [re.sub(r"\s+", " ", l).strip() for l in text.splitlines()]
    return "\n".join(l for l in lines if l)


def profile_from_text(text: str, model) -> dict:
    """포트폴리오 텍스트(또는 HTML) → {skills, certs, years}. 같은 역량은 정규화 키로 한 번만."""
    if re.search(r"<(html|body|div|p)\b", text[:5000], re.I):
        text = html_to_text(text)
    lines = [l.strip(" •-·*\t") for l in re.split(r"[\n。]|(?<=[.!?])\s", text) if len(l.strip()) > 1][:400]
    preds = model.predict(lines) if lines else []
    skills, certs, seen, years = [], [], set(), 0.0
    for line, p in zip(lines, preds):
        ents = []
        for e in p:
            a, b = e["start"], e["end"]
            before = line[a - 1] if a > 0 else " "
            after = line[b] if b < len(line) else " "
            # 단어 중간에서 잘린 조각 버림 ("gvect", "nder", "베딩")
            if (before.isascii() and before.isalnum()) or (after.isascii() and after.isalnum() and e["text"][-1:].isascii()) \
                    or ("\uac00" <= before <= "\ud7a3" and "\uac00" <= e["text"][:1] <= "\ud7a3"):
                continue
            # 소문자 태그 나열("fastapi postgresql docker")은 낱개로
            if e["label"] == "SKILL" and " " in e["text"] and e["text"] == e["text"].lower() and e["text"].isascii():
                ents += [{**e, "text": w} for w in e["text"].split()]
            else:
                ents.append(e)
        for e in ents:
            if e["label"] == "EXP":
                y = exp_years(e["text"])
                years = max(years, y or 0)
                continue
            k = (norm(e["text"], e["label"]), e["label"])
            if k in seen:
                continue
            seen.add(k)
            (skills if e["label"] == "SKILL" else certs).append(e["text"])
    return {"skills": skills, "certs": certs, "years": years}


def recommend_projects(gaps: list[dict], have: list[str], role: str, n: int = 3) -> list[dict]:
    """gaps: frequency() 의 미충족 행 (EXP 제외). 여러 부족 역량을 한 프로젝트로 묶어 제안."""
    from openai import OpenAI

    def why(g: dict) -> str:
        if "필수" in g:
            return f"필수 {g['필수']}·우대 {g['우대']}개 공고"
        return f"공고 {g.get('공고 수', 0)}개"
    targets = [f"{g['역량']} ({why(g)})" for g in gaps if g["라벨"] == "SKILL"][:8]
    if not targets:
        return []
    cfg = load_config()["teacher"]
    prompt = (f"희망 직무: {role}\n"
              f"보유 기술: {', '.join(have[:30]) or '없음'}\n"
              f"채용공고에서 자주 요구되지만 아직 없는 기술 (빈도순): {', '.join(targets)}\n\n"
              f"부족 기술을 실제로 써 보게 되는 포트폴리오 프로젝트 {n}개를 제안해라. 규칙:\n"
              "- 한 프로젝트가 부족 기술 2~4개를 함께 다루게 묶고, 빈도 높은 기술을 먼저 포함한다.\n"
              "- 보유 기술을 기반으로 확장하는 형태로 (uses_existing 에 활용하는 보유 기술).\n"
              "- 개인이 1~3주 안에 끝낼 수 있는 크기. 무료로 구할 수 있는 데이터·도구만.\n"
              "- steps 는 3~5개, 구체적인 동사로. deliverable 은 면접에서 보여줄 결과물 한 줄.\n"
              "- covers 에는 위 부족 기술 이름을 그대로 쓴다. 한국어로.")
    try:
        client = OpenAI(api_key=secret("OPENAI_API_KEY"))
        resp = client.chat.completions.create(
            model=cfg["model"], temperature=0.4,
            response_format={"type": "json_schema", "json_schema": {"name": "projects", "schema": PROJECT_SCHEMA, "strict": True}},
            messages=[{"role": "system", "content": "너는 AI 엔지니어 채용을 잘 아는 커리어 코치다."},
                      {"role": "user", "content": prompt}],
        )
        return json.loads(resp.choices[0].message.content)["projects"]
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"추천 생성 실패: {type(e).__name__}: {scrub(str(e))[:150]}") from None
