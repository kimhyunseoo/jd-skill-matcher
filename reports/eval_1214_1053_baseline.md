# 평가 리포트 2026-12-14 10:53 (baseline)

gold: 100문장 (공기업 40 · 사기업 60), 엔티티 {'CERT': 18, 'EXP': 3, 'SKILL': 72}

## llm

- sent_per_sec: 5.15
- sent_per_sec_parallel: 40.29
- cost_per_1k_usd: 0.0617
- model: gpt-4.1-mini
- prompt_version: label-v3

| 구분 | 라벨 | P | R | F1 | 정답 수 |
|---|---|---|---|---|---|
| all | SKILL | 0.933 | 0.972 | 0.952 | 72.0 |
| all | CERT | 1.000 | 0.889 | 0.941 | 18.0 |
| all | EXP | 1.000 | 1.000 | 1.000 | 3.0 |
| all | micro | 0.947 | 0.957 | 0.952 | 93.0 |
| all | macro | 0.978 | 0.954 | 0.965 | 93.0 |
| public | SKILL | 0.000 | 0.000 | 0.000 | 0.0 |
| public | CERT | 1.000 | 0.889 | 0.941 | 18.0 |
| public | EXP | 1.000 | 1.000 | 1.000 | 1.0 |
| public | micro | 0.944 | 0.895 | 0.919 | 19.0 |
| public | macro | 0.667 | 0.630 | 0.647 | 19.0 |
| private | SKILL | 0.946 | 0.972 | 0.959 | 72.0 |
| private | EXP | 1.000 | 1.000 | 1.000 | 2.0 |
| private | micro | 0.947 | 0.973 | 0.960 | 74.0 |
| private | macro | 0.973 | 0.986 | 0.980 | 74.0 |

오류 예 (놓침 / 잘못 잡음):
- `한국사능력검정시험(접수마감일 기준 인증등급 3급 이상) : 서류전형 및 면접전형에서 각 2점` — 놓침 ['한국사능력검정시험/CERT'] / 잘못 []
- `OA관련 자격증 및 운전면허증 보유자는 작업원 등록심사 시 자격증 보유점수 인정가능` — 놓침 [] / 잘못 ['OA/SKILL']
- `운전면허 자격 소지자(제1종 또는 제2종)` — 놓침 ['운전면허/CERT'] / 잘못 []
- `(사기업 문장 비공개)` — 놓침 ['Triton Inference Server/SKILL', 'LLM/SKILL'] / 잘못 ['Triton/SKILL']
- `(사기업 문장 비공개)` — 놓침 [] / 잘못 ['AI/SKILL']
- `(사기업 문장 비공개)` — 놓침 [] / 잘못 ['Machine Learning Engineer/SKILL', 'ML 프레임워크/SKILL']

## ner

- sent_per_sec: 31.13
- cost_per_1k_usd: 0.0
- device: cpu
- train: {'model': 'klue/roberta-base', 'lr': 5e-05, 'epochs': 5, 'batch': 32, 'max_len': 128, 'seed': 42, 'n_train': 6528, 'n_val': 715, 'val': {'precision': 0.6563146997929606, 'recall': 0.7511848341232228, 'f1': 0.7005524861878454}, 'trained_at': '2026-12-14T01:43'}

| 구분 | 라벨 | P | R | F1 | 정답 수 |
|---|---|---|---|---|---|
| all | SKILL | 0.770 | 0.792 | 0.781 | 72.0 |
| all | CERT | 0.636 | 0.778 | 0.700 | 18.0 |
| all | EXP | 0.286 | 0.667 | 0.400 | 3.0 |
| all | micro | 0.709 | 0.785 | 0.745 | 93.0 |
| all | macro | 0.564 | 0.745 | 0.627 | 93.0 |
| public | SKILL | 0.000 | 0.000 | 0.000 | 0.0 |
| public | CERT | 0.636 | 0.778 | 0.700 | 18.0 |
| public | EXP | 0.250 | 1.000 | 0.400 | 1.0 |
| public | micro | 0.536 | 0.789 | 0.638 | 19.0 |
| public | macro | 0.295 | 0.593 | 0.367 | 19.0 |
| private | SKILL | 0.792 | 0.792 | 0.792 | 72.0 |
| private | EXP | 0.333 | 0.500 | 0.400 | 2.0 |
| private | micro | 0.773 | 0.784 | 0.778 | 74.0 |
| private | macro | 0.562 | 0.646 | 0.596 | 74.0 |

오류 예 (놓침 / 잘못 잡음):
- `OA관련 자격증 및 운전면허증 보유자는 작업원 등록심사 시 자격증 보유점수 인정가능` — 놓침 ['운전면허/CERT'] / 잘못 ['운전면허증/CERT']
- `채용인원 : IT 사업관리·컨설팅(2명) / 플랫폼 아키텍처 설계·운영(2명) / 사이버위협 분석·대응(2명` — 놓침 ['KICPA/CERT'] / 잘못 ['CPA/CERT']
- `TOEIC 700점 이상, TEPS 264점 이상, TOEFL 550점(PBT) / 79점(IBT) 이상, ` — 놓침 ['TOEFL 550점/CERT', 'G-TELP Level2/CERT'] / 잘못 ['TOEFL 550점(PBT)/CERT', 'T/CERT', 'G-TELP Level2의/CERT']
- `운전면허 자격 소지자(제1종 또는 제2종)` — 놓침 [] / 잘못 ['제1종/CERT', '제2종/CERT']
- `) ① 전기 또는 ICT분야 산업기사 이상 ② 감리원 자격(중급 이상) ③ 정보통신 기술자 경력수첩(중급 이` — 놓침 [] / 잘못 ['산업기사/CERT']
- `유기계약직(경력)` — 놓침 [] / 잘못 ['직/EXP']
- `해당분야의 학사학위 소지자(졸업예정자 포함) 또는 전문학사 졸업 후 2년이상 해당분야 경력이 있는 자` — 놓침 [] / 잘못 ['2년/EXP']
- `IT 사업관리·컨설팅` — 놓침 [] / 잘못 ['IT 사업관리/SKILL', '컨설팅/SKILL']
- `[기술 6급-내압용기검사 2명]` — 놓침 [] / 잘못 ['6급/EXP']
- `(사기업 문장 비공개)` — 놓침 ['Multimodal/SKILL'] / 잘못 ['Multimodal policy/SKILL']
- `(사기업 문장 비공개)` — 놓침 ['Multi-Agent/SKILL'] / 잘못 []
- `(사기업 문장 비공개)` — 놓침 ['VLM/SKILL'] / 잘못 ['VLM Fine-tuning/SKILL', '프롬프트/SKILL']

## 데이터 품질

```json
{
 "preprocess.json": {
  "postings": {
   "public": 1500,
   "private": 40
  },
  "excluded": {
   "attachment_only": 127
  },
  "removed_lines": {
   "age": 813,
   "military": 1266,
   "no_limit": 1059,
   "too_short": 934,
   "availability": 593,
   "disqualify": 1192,
   "refer": 353,
   "residence": 264,
   "header": 433,
   "location": 47
  },
  "sentences": {
   "public/normal": 15324,
   "public/normal/unique": 7618,
   "public/social_pref": 6439,
   "public/social_pref/unique": 2694,
   "leak_removed_from_train": 4940,
   "private/normal": 444,
   "private/normal/unique": 443,
   "private/social_pref": 1,
   "private/social_pref/unique": 1
  },
  "splits": {
   "train": 1178,
   "val": 169,
   "test": 66
  },
  "split_by_sector": {
   "public/val": 161,
   "public/train": 1161,
   "public/test": 51,
   "private/val": 8,
   "private/test": 15,
   "private/train": 17
  }
 },
 "label_silver.json": {
  "silver.jsonl": {
   "sentences": 7243,
   "with_entity": 2149,
   "entities": 4227,
   "by_label": {
    "EXP": 1055,
    "CERT": 1961,
    "SKILL": 1211
   },
   "dropped": 477,
   "dropped_ratio": 0.1014,
   "by_sector": {
    "public": 6952,
    "private": 291
   }
  },
  "llm_test.jsonl": {
   "sentences": 594,
   "with_entity": 162,
   "entities": 313,
   "by_label": {
    "CERT": 55,
    "EXP": 57,
    "SKILL": 201
   },
   "dropped": 35,
   "dropped_ratio": 0.1006,
   "by_sector": {
    "public": 443,
    "private": 151
   }
  }
 }
}
```