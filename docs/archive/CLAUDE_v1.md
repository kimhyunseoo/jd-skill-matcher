# CLAUDE.md — 개발 규칙 & AI Agent 작업 지침

> 이 파일은 AI 페어 프로그래머(Claude)와 사람이 함께 지키는 규칙이다. 상태: v0.2 (2026-12-11, 로컬 LLM·증류 반영)
> 이 결과물은 **프로토타입**이다. 다듬기보다 핵심 AI를 직접 만들고 검증하는 데 시간을 쓴다.

## 0. 먼저 읽을 것 (Repo is Spec)
1. [PRD.md](PRD.md) — 무엇을 만드는가. **구현의 기준.** PRD에 없는 기능은 만들지 않는다.
2. [DECISION.md](DECISION.md) — 왜 그렇게 정했는가. 결정과 충돌하는 구현을 하지 않는다.
3. 이 파일 — 어떻게 작업하는가.

명세와 코드가 다르면 **코드를 고치기 전에** 사용자에게 알리고, 명세를 바꿔야 하면 PRD와 DECISION을 먼저 고친다.

## 1. 프로젝트 한 줄
목표 직무의 채용 공고에서 요구 역량을 LLM으로 추출하고, 내 경험과 의미 기반으로 매칭해 목표 달성도·지원 가능 공고·갭·보완 프로젝트를 보여주는 1인용 로컬 대시보드.
고정 파이프라인: `수집 → 자격 필터 → 추출 → 정규화 → 매칭 → 종합 → 추천 → 대시보드` (Agent 아님, D-001)
기본 실행은 **로컬 오픈소스 LLM(Ollama)** 이고, 추출은 직접 증류·파인튜닝한 모델로 교체한다 (F9, D-023~024).

## 2. 역할 분담 (가장 중요)

사용자는 AI 엔지니어 지망생이고, **AI 핵심 로직을 직접 짜며 배우는 것**이 이 프로젝트의 목표다.

### 🔒 사용자 구역 — AI는 구현 코드를 쓰지 않는다
| 경로 | 내용 |
|---|---|
| `src/jdmatch/extract/` | 추출 프롬프트, LLM 출력 스키마, 추출 로직 |
| `src/jdmatch/normalize/` | 같은 역량 묶기 (임베딩 군집, 동의어) |
| `src/jdmatch/match/` | 경험 문장 분할, 검색, 충족/부분/미충족 판정 |
| `src/eval/` | 평가 스크립트 (정밀도/재현율, 판정 정확도) |
| `train/finetune_lora.ipynb` | LoRA 설정, 학습 루프, 하이퍼파라미터 (Colab) |
| `eval/labels/` | 정답 라벨 |

이 구역에서 AI가 할 수 있는 것:
- 파일 구조, 함수 시그니처, 타입, docstring, `TODO(user):` 주석 만들기
- 사용자가 요청하면 **리뷰** (버그, 엣지 케이스, 개선 방향을 지적. 고친 코드를 통째로 주지 않는다)
- 개념 질문에는 **설명과 힌트** 위주로 답하기 (의사코드 수준까지. 완성 코드는 사용자가 명시적으로 요청할 때만)

이 구역에서 AI가 하지 않는 것:
- `TODO(user)` 채우기, 로직 대신 구현하기, "참고용"이라며 완성 코드 붙이기

### 🤖 AI 구역 — AI가 작성, 사용자는 리뷰
뼈대·설정, `train/make_dataset.py`(교사 출력 → 학습 데이터), `train/serve/`(GGUF 변환·Ollama Modelfile), `schemas.py`(도메인 엔티티), `db.py`, `llm/`(NIM 클라이언트), `sources/`(공고 수집), `loaders.py`, `eligibility.py`, `aggregate.py`, `recommend/`(F8, D-015), `pipeline.py`, `src/dashboard/`, 테스트, 문서 초안.

### 경계 규칙
- AI 구역 코드가 사용자 구역 함수를 부를 때는 **시그니처만 보고** 호출한다. 사용자 구현이 아직 없으면 `NotImplementedError`가 그대로 드러나게 둔다 (가짜 구현으로 감추지 않는다).
- 대시보드·종합 개발용 가짜 데이터가 필요하면 `data/fixtures/`의 고정 JSON으로 해결한다.

## 3. 반드시 지킬 규칙
- **git:** 사용자가 요청하기 전에는 `git commit`, `git push` 금지.
- **비밀값:** API 키·비밀번호는 `.env`에만 둔다. 코드·문서·로그에 쓰지 않는다. `.env.example`에는 키 이름만 적는다.
- **의사결정 기록:** 결정이 생기면 바로 `DECISION.md`에 `상황 / 선택지 / 결정 / 근거` 형식으로 추가한다. 번호는 이어서 붙인다 (D-020 …).
- **명령어 안내:** 항상 **실행 위치**(프로젝트 루트 등)와 **조건**(venv 활성화, `.env` 필요 등)을 함께 적는다. 사용자 환경은 Intel Mac + zsh.
- **답변:** 한국어로, 짧게, 단계별로.
- **범위:** PRD §10 범위 밖 항목(로그인, 배포, 강의 추천, OCR, 대량 크롤링 등)은 제안만 하고 만들지 않는다.

## 4. 기술 스택 (D-004~006)
| 영역 | 선택 |
|---|---|
| 언어 | Python 3.11 (venv) |
| 대시보드 | Streamlit |
| 저장소 | SQLite (`data/app.db`), 임베딩은 BLOB, 유사도는 numpy |
| LLM·임베딩 | **Ollama 로컬 (기본)**: Qwen2.5, `bge-m3` / NVIDIA NIM: 교사·비교용. 둘 다 OpenAI 호환이라 `openai` SDK 하나로 (`llm.backend`) |
| 파인튜닝 | Colab GPU: `transformers` + `peft` + `trl` → GGUF (llama.cpp) → Ollama |
| 검증 | Pydantic v2 |
| 수집 | `httpx` + `beautifulsoup4` (사람인 API 응답 URL만, D-019) |
| 테스트 | pytest (네트워크 호출 없이) |

새 라이브러리를 추가하려면 먼저 이유를 말하고 사용자 동의를 받는다.

## 5. 코드 규칙
- 타입 힌트 필수. 엔티티는 `schemas.py`의 Pydantic 모델 하나만 쓴다 (dict로 돌려쓰지 않기).
- 모든 LLM·임베딩 호출은 `src/jdmatch/llm/client.py`를 거친다 (캐시, 재시도, 로그를 한곳에서). 백엔드·모델은 코드가 아니라 `config.yaml llm`에서 고른다.
- 모델명, 임계값, 가중치, 버전 문자열은 `config.yaml`에 둔다. 코드에 숫자를 박지 않는다.
- LLM 호출은 `temperature=0`. 출력에는 버전(`extractor_version`, `matcher_version`, `recommender_version`)을 남긴다.
- 프롬프트는 코드 문자열이 아니라 `prompts/` 아래 파일로 두고, 바꾸면 파일명 버전을 올린다 (`ext-v1.md` → `ext-v2.md`).
- 같은 입력 + 같은 버전이면 API를 다시 부르지 않는다 (입력 해시 캐시).
- 함수는 작게, 단계별 모듈은 입력·출력이 엔티티인 순수 함수에 가깝게. DB 읽기·쓰기는 `pipeline.py`에서.

## 6. 공고 수집 규칙 (D-018, D-019)
- 공고 목록은 사람인 공식 API로만 찾는다. 본문은 **그 API가 준 URL만** 가져온다. 목록 페이지는 크롤링하지 않는다.
- robots.txt에서 막힌 경로(`/zf_user/recruit/view/` 등)는 요청하지 않는다.
- 한 번 실행에 최대 30건, 요청 간격 3초 이상, 응답은 `data/cache/`에 저장하고 재요청하지 않는다.
- 본문이 이미지뿐이면 건너뛰고 `skipped_image_only`로 기록한다.
- 수집 원문은 git에 넣지 않는다. 제출·발표용은 익명화한 `data/postings_sample/`만 쓴다.

## 6-1. 학습 데이터·모델 규칙 (F9, D-024)
- **평가용 정답 공고(`eval/labels/extraction/`)는 학습 데이터에 절대 넣지 않는다.** `make_dataset.py`가 자동으로 제외하고, 제외 목록을 출력한다.
- 교사 출력은 스키마 검증 + 원문 인용 검사를 통과한 것만 쓴다. 버린 개수와 이유를 기록한다.
- 학습 데이터·LoRA 가중치·GGUF는 `train/out/`(git 제외)에만 둔다. 공개 배포하지 않는다.
- 학습할 때 쓴 프롬프트 버전(`ext-vN`)과 추론할 때 프롬프트 버전을 맞춘다.

## 7. 평가 하네스 규칙 (Harness Engineering)
- 프롬프트, 모델, 임계값, 정규화 방식을 바꾸면 **같은 평가 스크립트를 다시 돌린다.**
- 결과는 `eval/runs/{timestamp}_{target}.json`에 저장 (config, 지표, 한 줄 메모).
- 의미 있는 변화(지표 ±0.05 이상 또는 설정 변경 채택)는 DECISION.md에 전후 수치와 함께 기록한다.
- 평가 라벨 공고는 고정한다. 라벨 파일은 사용자만 고친다.

## 8. 디렉터리 구조
```
project/
├── PRD.md · DECISION.md · README.md · CLAUDE.md
├── .env.example            # NIM_API_KEY, SARAMIN_ACCESS_KEY (이름만)
├── .gitignore              # .env, data/app.db, data/cache/, data/postings/, data/experiences.yaml
├── requirements.txt
├── config.yaml             # 모델명, 가중치, 임계값, 버전, 수집 한도
├── design/                 # UI 시안 (goal_progress_bar.html)
├── data/
│   ├── experiences.example.yaml   # 제출용 샘플 (실제 구조와 동일)
│   ├── experiences.yaml           # 내 원본 (git 제외)
│   ├── synonyms.yaml              # 수동 동의어 사전
│   ├── postings_sample/           # 익명화 샘플 공고 (제출용)
│   ├── postings/                  # 수집 원문 (git 제외)
│   ├── fixtures/                  # 대시보드 개발용 고정 결과 JSON
│   ├── cache/                     # API·LLM 응답 캐시 (git 제외)
│   └── app.db                     # SQLite (git 제외)
├── eval/
│   ├── labels/extraction/*.yaml   # 🔒 정답: 공고별 요구 역량
│   ├── labels/matching.yaml       # 🔒 정답: 역량별 판정
│   └── runs/                      # 평가 실행 기록
├── train/
│   ├── make_dataset.py            # 🤖 교사 추출 → 검증 → train/val JSONL (정답 공고 제외)
│   ├── finetune_lora.ipynb        # 🔒 Colab LoRA 학습
│   ├── serve/                     # 🤖 GGUF 변환 안내 · Ollama Modelfile
│   └── out/                       # 데이터·가중치 (git 제외)
├── src/
│   ├── jdmatch/
│   │   ├── config.py              # 🤖 config.yaml + .env 로드
│   │   ├── schemas.py             # 🤖 PRD §6 엔티티 (Pydantic)
│   │   ├── db.py                  # 🤖 SQLite 테이블·읽기·쓰기
│   │   ├── loaders.py             # 🤖 프로필·경험 YAML 로드·검증
│   │   ├── llm/client.py          # 🤖 NIM chat·embedding, 캐시, 재시도
│   │   ├── sources/               # 🤖 base.py · saramin_api.py · scrape.py · local.py
│   │   ├── eligibility.py         # 🤖 지원 자격 판정 (규칙)
│   │   ├── extract/               # 🔒 extractor.py · output_schema.py · prompts/ext-v1.md
│   │   ├── normalize/             # 🔒 normalizer.py
│   │   ├── match/                 # 🔒 units.py · matcher.py
│   │   ├── aggregate.py           # 🤖 빈도·준비도·달성도·우선순위 (PRD §7)
│   │   ├── recommend/             # 🤖 recommender.py · prompts/rec-v1.md (F8)
│   │   └── pipeline.py            # 🤖 CLI: 단계 실행·DB 저장
│   ├── dashboard/
│   │   ├── app.py                 # 🤖 Streamlit 진입점 (헤더: 목표 달성도 바)
│   │   ├── components/goal_bar.py # 🤖 design 시안을 컴포넌트로
│   │   └── pages/                 # 🤖 종합 · 공고별 · 갭 · 추천
│   └── eval/                      # 🔒 eval_extraction.py · eval_matching.py · common.py
└── tests/                         # 🤖 AI 구역 단위 테스트 (네트워크 없음)
```
🔒 = 사용자 구역 (AI는 시그니처·TODO만) · 🤖 = AI 구역

## 9. 자주 쓰는 명령
모두 **프로젝트 루트**에서 실행. 2번부터는 **venv 활성화** 상태.
```bash
python3.11 -m venv .venv            # 1. 최초 1회
source .venv/bin/activate           # 2. 터미널 열 때마다
pip install -r requirements.txt && pip install -e .   # 3. 최초 1회 (src/ 패키지 등록)
cp .env.example .env                # 4. 최초 1회, 키 채우기
ollama pull qwen2.5:3b && ollama pull bge-m3   # 5. 최초 1회 (Ollama 앱 설치 후)

python -m jdmatch.pipeline fetch --source sample               # 키 없이: 샘플 공고 수집
python -m jdmatch.pipeline run --source sample                 # 전체 단계 (기본: 로컬 Ollama, 키 불필요)
JDM_LLM_BACKEND=nim python -m jdmatch.pipeline run --source sample   # NIM으로 (NIM_API_KEY 필요)
python -m train.make_dataset --teacher nim                     # 학습 데이터 생성 (수집된 공고 필요)
python -m jdmatch.pipeline run --source scrape --role "AI Engineer" --limit 20   # 사람인 키 필요
python -m jdmatch.pipeline fetch --source scrape --urls "https://www.saramin.co.kr/...rec_idx=..."  # 키 없이 URL 지정
python -m jdmatch.pipeline status                              # DB 현황
python -m eval.eval_extraction --note "ext-v2: 우대 구분 강화"
pytest                                                         # 네트워크 없이
```
종료 코드: 0 성공 · 2 사용자 구역 미구현(TODO) · 3 설정(.env) 필요

## 10. 완료 기준 (작업 하나를 끝냈다고 말하기 전에)
- PRD의 해당 기능 요구사항을 다시 읽고 빠진 것이 없는지 확인한다.
- AI 구역 코드는 `pytest`와 실제 실행(파이프라인 또는 대시보드)으로 확인한다. 확인 못 한 것은 못 했다고 말한다.
- 결정이 있었으면 DECISION.md에 기록했는지 확인한다.
- 사용자 구역을 건드리지 않았는지 확인한다.
