# CLAUDE.md — 개발 규칙 & AI Agent 작업 지침

> v2.0 (2026-12-14) · v1 지침은 `docs/archive/CLAUDE_v1.md`
> 프로토타입이다. 다듬기보다 **NER 학습·평가를 제대로** 하는 데 시간을 쓴다.

## 0. 먼저 읽을 것 (Repo is Spec)
1. [PRD.md](PRD.md) — 구현의 기준. PRD에 없는 기능은 만들지 않는다.
2. [DECISION.md](DECISION.md) — 결정과 충돌하는 구현을 하지 않는다.
3. 이 파일.

명세와 코드가 어긋나면 코드보다 먼저 사용자에게 알리고, 필요하면 PRD·DECISION을 먼저 고친다.

## 1. 프로젝트 한 줄
알리오(공기업)·수동 입력(사기업) 채용공고의 지원자격·우대조건에서 **직접 파인튜닝한 `klue/roberta-base` NER**로 SKILL·CERT·EXP를 추출하고, 내 역량과 비교해 역량 빈도 순위·준비도를 보여준다. 고정 파이프라인 (Agent 아님, D-009).

## 2. 작업 방식
- **한 번에 한 단계씩.** PRD §14 마일스톤 순서대로 진행하고, 단계마다 사용자 확인 후 다음으로 간다.
- 단계가 끝날 때마다 **확인 방법**을 함께 준다: 결과 파일 경로, 개수, 샘플 출력 2~5개.
- **학습·평가 코드에는 핵심 개념 설명을 붙인다** (사용자가 발표에서 설명할 수 있게). 예: BIO 태그, 서브워드 정렬과 `-100`, 엔티티 단위 F1, 데이터 누수. 코드 주석은 짧게, 설명은 답변에서 3~5줄.
- 역할 (D-014): AI가 코드 작성 · 사용자가 라벨링 가이드라인 결정, gold 검수, 결과 해석.

## 3. 반드시 지킬 규칙
- **git:** 사용자가 요청하기 전에는 `git commit`, `git push` 금지.
- **비밀값:** API 키는 `.env`에서만 읽는다. 코드·로그·출력·예외 메시지에 절대 남기지 않는다.
  - 키가 요청 URL에 들어가는 경우 예외를 잡아 **URL 없이** 다시 던진다 (`httpx` 예외 메시지에는 URL이 찍힌다).
  - 키는 가능하면 POST body로 보낸다. 디버그 출력에 요청 객체를 통째로 찍지 않는다.
- **커밋 대상 아님:** `.env`, `data/raw/`, `models/`, `my_profile.yaml`
- **의사결정:** 생기는 즉시 DECISION.md에 `상황 / 선택지 / 결정 / 근거`로 기록 (번호 이어서).
- **명령어:** 실행 위치(프로젝트 루트 등)와 조건(`.venv` 활성화, `.env` 필요, Colab 등)을 함께 적는다. 사용자 환경은 Intel Mac + zsh.
- **답변:** 한국어, 짧게, 단계별로.
- **범위:** PRD §12 범위 밖(스크래핑, 첨부 파싱, 로그인, Agent 등)은 만들지 않는다.

## 4. 데이터·모델 규칙
- 라벨은 **문자 위치(span)** 로 저장, BIO는 학습 시 `offset_mapping`으로 생성 (D-011).
- **공고 단위 분할** + 중복 문장 제거, train/test 겹침 0 자동 검사 (D-010).
- **gold 공고는 silver 학습에 절대 넣지 않는다.** 분할 파일(`splits.json`)이 유일한 기준.
- LLM 라벨링과 gold 검수는 **같은 가이드라인**(PRD §8)과 같은 프롬프트 버전을 쓴다. 프롬프트는 파일로 두고 버전을 기록.
- 시드 고정. 모델 이름·하이퍼파라미터·데이터 버전을 `reports/`에 함께 남긴다.
- 수집은 JSONL에 저장 후 재사용, 같은 페이지 재요청 금지, 요청 간 대기.

## 5. 평가 하네스 규칙
- 지표: seqeval 엔티티 단위 strict P/R/F1 — 라벨별, micro/macro, 공기업·사기업 분리.
- 비교: LLM teacher vs 파인튜닝 NER (F1 · 문장/초 · 1,000문장당 비용).
- 설정을 바꾸면 같은 스크립트로 다시 돌리고 결과를 `reports/`에 쌓는다. 채택한 변경은 DECISION에 전후 수치와 함께.
- 데이터 품질 수치(제외 공고, 중복 제거, 버린 엔티티 비율)도 리포트에 포함.

## 6. 기술 스택
Python 3.11 (`.venv`) · Hugging Face `transformers`, `datasets` · `seqeval` · Streamlit · `httpx` · `pyyaml` · 학습: Colab T4 / 로컬 Intel Mac은 추론만 · Teacher: OpenAI API (JSON Schema 출력, 모델명·단가는 `config.yaml`)
새 라이브러리는 이유를 말하고 동의를 받은 뒤 추가.

## 7. 디렉터리 구조
```
project/
├── PRD.md · DECISION.md · README.md · CLAUDE.md
├── .env.example                 # ALIO_API_KEY, OPENAI_API_KEY (이름만)
├── .gitignore                   # .env, data/raw/, models/, data/my_profile.yaml
├── requirements.txt
├── config.yaml                  # 모델명, 하이퍼파라미터, 경로, 프롬프트 버전, 시드
├── docs/archive/                # v1 설계 문서
├── scripts/
│   ├── alio_probe.py            # (기존) API 응답 확인
│   └── alio_count.py            # (기존) 건수 조회
├── data/
│   ├── raw/                     # (git 제외) alio_it.jsonl, private_jd.txt
│   ├── processed/               # postings.jsonl, sentences.jsonl
│   ├── labeled/                 # silver.jsonl, gold.jsonl, splits.json
│   ├── synonyms.yaml
│   └── my_profile.example.yaml  # my_profile.yaml 은 git 제외
├── src/jdskill/
│   ├── config.py                # .env·config.yaml 로드 (키 마스킹)
│   ├── sources/                 # base.py(JobSource) · alio.py · manual.py · saramin.py(TODO)
│   ├── preprocess.py            # 문장 분리, 공통 문구 제거, 중복 제거, 분할
│   ├── labeling/
│   │   ├── prompts/label-v1.md  # PRD §8 가이드라인 기반
│   │   ├── llm_label.py         # teacher 호출 → span 검증 → silver
│   │   └── spans.py             # 부분 문자열 → 문자 위치, BIO 변환
│   ├── ner/predict.py           # 학습된 모델 로드·추론 (Mac CPU)
│   ├── matching.py              # 정규화·동의어·연차 비교·빈도·준비도
│   ├── recommend.py             # P2: 인터페이스 + TODO
│   └── app.py                   # Streamlit
├── notebooks/train_ner.ipynb    # Colab T4 학습
├── models/ner/                  # (git 제외) 학습된 모델
├── eval/evaluate.py             # seqeval, 공공/사기업, LLM vs NER → reports/
├── reports/                     # eval_*.json, eval_*.md
└── tests/                       # spans·BIO 정렬·분할 겹침·매칭 단위 테스트
```

## 8. 완료 기준 (단계를 끝냈다고 말하기 전에)
- PRD의 해당 마일스톤 산출물과 확인 방법을 다시 확인한다.
- 실제로 실행해 개수·샘플을 보여준다. 확인 못 한 것은 못 했다고 말한다.
- 결정이 있었으면 DECISION에 기록했는지 확인한다.
