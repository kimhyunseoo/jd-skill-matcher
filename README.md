# jd-skill-matcher

> 채용공고에서 요구 역량을 **직접 파인튜닝한 NER 모델**로 뽑아, 내 역량과 비교해 "무엇부터 준비할지"를 보여주는 프로토타입.
> **🚀 배포: [https://jd-skill-matcher-fjec5spjkok2p2zwsrsckg.streamlit.app](https://jd-skill-matcher-fjec5spjkok2p2zwsrsckg.streamlit.app)** (잠들어 있으면 "Wake up" 후 1~2분)
>
> AI Agent 개별 프로젝트 · 2026-12-14 · 명세 [PRD.md](PRD.md) · 결정 기록 [DECISION.md](DECISION.md) · AI 작업 지침 [CLAUDE.md](CLAUDE.md)

## 왜 만들었나
공고를 수십 개 읽어도 "자주 요구되는 역량이 뭔지, 나는 뭐가 부족한지"가 정리되지 않는다. LLM API로 매번 추출하면 비용·속도·재현성이 API에 묶인다.
그래서 **LLM은 선생님(teacher)으로만 쓰고, 공고 역량 추출 전용 작은 모델(student)을 직접 학습**해 로컬 CPU에서 돌린다 (D-001, D-002).

## 결과 한눈에
gold 100문장(공기업 40 · 사기업 60, 사람이 검수) · seqeval 엔티티 단위 strict · `reports/eval_*.md`

| | micro F1 | 공기업 | 사기업 | 속도 (CPU) | 1,000문장당 비용 |
|---|---|---|---|---|---|
| LLM teacher (gpt-4.1-mini, 프롬프트 v3) | 0.952 | 0.919 | 0.960 | 5.2문장/초 (순차) | $0.062 |
| **내 NER** (klue/roberta-base) | 0.745 | 0.638 | 0.778 | 31문장/초 | $0 |
| **내 NER + 경계 후처리** (D-020) | **0.792** | **0.818** | 0.784 | 30문장/초 | $0 |

- 라벨별 (후처리 후): SKILL 0.786 · CERT 0.872 · EXP 0.500 (gold EXP 정답 3개라 신뢰 낮음)
- LLM 점수는 gold 초안이 LLM 출력이라 유리하게 나온다. 사람이 고친 6문장만 감점됨 (D-019)
- 후처리 규칙은 gold 오류를 보고 만들었다. 그래서 규칙 설계에 쓰지 않은 silver val로 따로 확인했다: 0.698 → 0.714 (D-020)

## 파이프라인 (고정 파이프라인, Agent 아님 · D-009)
```
알리오 API (공기업 1,500)    사기업 공고 40 (직접 고른 링크·붙여넣기)
          └──────────┬──────────┘
          ① 수집 jdskill.collect           data/raw/*.jsonl (git 제외)
          ② 전처리 jdskill.preprocess       공통 문구 제거 · 사회형평 태그 · 공고 단위 분할 · 누수 제거
          ③ silver 라벨링 llm_label        OpenAI teacher → 원문 위치 검증 → silver.jsonl
          ④ gold 검수 gold make/load        test 100문장 사람이 수정 → gold.jsonl
          ⑤ 학습 notebooks/train_ner.ipynb  Colab T4, klue/roberta-base 토큰 분류(BIO)
          ⑥ 평가 eval/evaluate.py           LLM vs NER: F1 · 속도 · 비용 → reports/
          ⑦ 추출·매칭·화면 extract / matching / app.py
```

## 실행
프로젝트 루트, Python 3.11 venv, `.env`(`ALIO_API_KEY`, `OPENAI_API_KEY`, 이름은 `.env.example`)
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt && pip install -e .
pip install torch transformers==4.46.3 seqeval streamlit   # 추론·평가·화면

python -m jdskill.collect alio                 # ① 공기업 1,500건
python -m jdskill.collect private              # ① data/raw/private_jd.txt 정리 (공고 사이 --- 한 줄)
python -m jdskill.preprocess                   # ②
python -m jdskill.labeling.llm_label           # ③ (약 3분, $0.5)
python -m jdskill.labeling.gold make           # ④ gold_review.txt 생성 → 직접 수정 → gold load
python -m jdskill.labeling.gold load
# ⑤ Colab에서 notebooks/train_ner.ipynb 실행 → ner_model.zip 을 models/ner/ 에 압축 해제
python eval/evaluate.py --tag 이름              # ⑥ reports/eval_*.md
python -m jdskill.extract                      # ⑦ 전체 공고 NER 추출 (약 4분)
streamlit run src/jdskill/app.py               # ⑦ 화면
pytest                                         # 단위 테스트 24개
```

## 배포 (Streamlit Community Cloud · D-025)
- **주소:** https://jd-skill-matcher-fjec5spjkok2p2zwsrsckg.streamlit.app — 사기업·공기업 공고 1,413개 분석 결과 포함, 프로젝트 추천(OpenAI)은 비용 때문에 꺼 둠
- 저장소에는 원문 대신 `data/deploy/`(추출 역량·공고 링크·필수/우대 표시)만 있다. 갱신: `python scripts/build_deploy_data.py`
- 모델은 GitHub Release `v1.0`의 `ner_model.zip` — 앱이 처음 뜰 때 자동으로 받는다 (`config.yaml deploy.model_url`).
- share.streamlit.io → New app → 이 저장소, branch `main`, main file `src/jdskill/app.py`, Python 3.11.
- 프로젝트 추천(OpenAI)을 켜려면 앱 Settings → Secrets에 `OPENAI_API_KEY = "..."`. 공개 링크라 비워 두는 것을 권장.

## 화면
- **내 준비도**: 역량 순위(필수 1점 · 우대 0.5점 가중, D-024), 내 충족 여부, 준비 우선순위 (SKILL 프로젝트로 보완 / CERT 시험 / EXP 채울 수 없음)
- **공고별**: 공고마다 준비도 %와 부족 역량, 출처 링크 (원문은 싣지 않음)
- **목표 공고 로드맵**: 원하는 공고를 붙여넣으면 내 NER이 필수/우대를 나눠 추출하고, 부족한 필수 → 우대 순서로 준비 단계를 안내 (추출은 API 호출 없음)
- **모델 성능**: `reports/` 평가 결과 비교표

예 — 사기업 AI 엔지니어 공고 38개, 예시 프로필: 상위 20개 역량 중 6개 충족. 가중 순위로 보면 ML(필수 15·우대 1) → LangGraph(필수 4·우대 7) → LangChain(필수 5·우대 4). 공기업으로 바꾸면 경력 2년 이상(175)·운전면허(165)·엑셀(103)·정보처리기사(93)가 위로 올라온다. **공공은 자격증·경력, 사기업은 기술스택.**

## 데이터와 품질 수치
| 단계 | 수치 |
|---|---|
| 수집 | 알리오 정보통신(NCS R600020) 마감 공고 1,500 · 사기업 40 (AI 엔지니어 중심, D-016) |
| 제외 | "첨부파일 참조"뿐인 공고 127 · 제거한 줄 6,954 (병역 1,266 · 결격 1,192 · "제한 없음" 1,059 …) · 사회형평 우대 6,440문장 |
| 누수 차단 | 공고 단위 train/val/test 분할, test와 같은 문장 4,940개 학습 제외, 겹침 0 자동 검사 (D-010) |
| silver | 7,243문장 · 엔티티 4,227 (CERT 1,961 · SKILL 1,211 · EXP 1,055) · 원문 위치 검증에서 버린 엔티티 10.1% |
| gold | 100문장 · 엔티티 93 · LLM 초안에서 사람이 고친 문장 6 |

## 엔티티 (PRD §8)
| 라벨 | 넣는 예 | 넣지 않는 예 |
|---|---|---|
| SKILL | Python, PyTorch, Docker, RAG, 정보보안 | 의사소통, 직무명, "AI" 단독 |
| CERT | 정보처리기사, TOEIC 700점, 운전면허 | "관련 자격증" |
| EXP | 경력 3년 이상, 신입, 경력무관 | 학력, "관련 분야" |

## 개발 과정에서 바꾼 것 (자세히는 DECISION.md)
| 본 문제 | 바꾼 것 |
|---|---|
| LLM API에 매번 의존 → "내 모델"이 아님 | NER로 재정의, LLM은 teacher (D-001) |
| 사기업 스크래핑은 판례·약관상 위험 | 직접 고른 공고만 수동 입력, 원문 비공개 (D-007, D-018) |
| 공공 공고에 "Python" 3건, "정보처리기사" 98건 | 공공=CERT·EXP, 사기업=SKILL 역할 분담, gold를 사기업 중심으로 (D-012) |
| 같은 문장이 수백 공고에 반복 → F1 부풀림 | 공고 단위 분할 + 중복 문장 학습 제외 (D-010) |
| LLM 라벨이 학력을 EXP로, 긴 구를 SKILL로 | 같은 60문장으로 프롬프트 v1→v3 비교 (D-019) |
| NER이 경계에 조사·괄호를 붙임 | 경계 후처리, val로 따로 확인 (D-020) |

## 한계와 다음 업데이트
- **teacher 라벨 불일치가 student로 전이**된다: "경력 5년 이상" vs "5년 이상" → EXP가 쪼개지는 오류. 다음: 라벨 정규화 후 재학습.
- **gold가 작다** (100문장, EXP 정답 3개). 다음: EXP 문장을 골라 gold 보강.
- 사기업 학습 데이터가 196문장뿐이다. 다음: 사람인 API 승인 시 `SaraminSource`(인터페이스만 있음, D-006)로 확장.
- 줄바꿈이 사라진 채 복붙된 공고 6개는 섹션 구분 실패 → 본문 통째로 처리.
- 추천: 포트폴리오에서 내 NER로 프로필 자동 추출 + OpenAI로 부족 기술을 묶은 프로젝트 추천 (D-023). Q-Net 일정 연동·PDF 업로드는 미구현.

## 보안·저작권
- API 키는 `.env`에서만 읽는다. 알리오 키는 POST body로 보내고, 예외 메시지에서 가린다 (`scrub`, 테스트 있음).
- `.env`, `data/raw/`(원문), 사기업 문장이 담긴 `data/processed/*.jsonl`·`data/labeled/*.jsonl`, `models/`, `data/my_profile.yaml`은 git 제외 (D-022). 공고 ID만 담은 `splits.json`은 커밋.
- 사기업 공고 원문은 저장소·화면·발표에 싣지 않고 추출 결과와 출처 링크만 쓴다.

## 구조
```
src/jdskill/  config · collect · preprocess · extract · matching · app
              sources/ (JobSource: alio · manual · saramin TODO)
              labeling/ (prompts/label-v1~v3 · llm_label · spans · gold)
              ner/ (predict · postprocess)
eval/evaluate.py   notebooks/train_ner.ipynb   scripts/compare_prompts.py
reports/ (eval_*.md/json · preprocess.json · label_silver.json · label_trials/)
docs/archive/ (v1 설계·코드)   docs/presentation_notes.md   tests/ (22개)
```

## AI 활용 방식
명세(PRD)·결정(DECISION)·작업 지침(CLAUDE.md)을 저장소에 두고, AI(Claude Code)는 그 명세대로 코드를 쓰고 단계마다 결과 파일·개수·샘플로 확인을 받았다 (Repo is Spec).
라벨링 가이드라인 결정, gold 검수, 결과 해석은 사람이 했다 (D-014). 프롬프트와 후처리 같은 설정 변경은 같은 입력으로 다시 돌려 전후 수치를 DECISION에 남겼다 (하네스).
