# 평가 리포트 2026-12-14 10:55 (postprocess)

gold: 100문장 (공기업 40 · 사기업 60), 엔티티 {'CERT': 18, 'EXP': 3, 'SKILL': 72}

## ner

- sent_per_sec: 30.26
- cost_per_1k_usd: 0.0
- device: cpu
- postprocess: True
- train: {'model': 'klue/roberta-base', 'lr': 5e-05, 'epochs': 5, 'batch': 32, 'max_len': 128, 'seed': 42, 'n_train': 6528, 'n_val': 715, 'val': {'precision': 0.6563146997929606, 'recall': 0.7511848341232228, 'f1': 0.7005524861878454}, 'trained_at': '2026-12-14T01:43'}

| 구분 | 라벨 | P | R | F1 | 정답 수 |
|---|---|---|---|---|---|
| all | SKILL | 0.781 | 0.792 | 0.786 | 72.0 |
| all | CERT | 0.809 | 0.944 | 0.872 | 18.0 |
| all | EXP | 0.400 | 0.667 | 0.500 | 3.0 |
| all | micro | 0.768 | 0.817 | 0.792 | 93.0 |
| all | macro | 0.663 | 0.801 | 0.719 | 93.0 |
| public | SKILL | 0.000 | 0.000 | 0.000 | 0.0 |
| public | CERT | 0.809 | 0.944 | 0.872 | 18.0 |
| public | EXP | 0.500 | 1.000 | 0.667 | 1.0 |
| public | micro | 0.720 | 0.947 | 0.818 | 19.0 |
| public | macro | 0.436 | 0.648 | 0.513 | 19.0 |
| private | SKILL | 0.803 | 0.792 | 0.797 | 72.0 |
| private | EXP | 0.333 | 0.500 | 0.400 | 2.0 |
| private | micro | 0.784 | 0.784 | 0.784 | 74.0 |
| private | macro | 0.568 | 0.646 | 0.599 | 74.0 |

오류 예 (놓침 / 잘못 잡음):
- `채용인원 : IT 사업관리·컨설팅(2명) / 플랫폼 아키텍처 설계·운영(2명) / 사이버위협 분석·대응(2명` — 놓침 ['KICPA/CERT'] / 잘못 ['CPA/CERT']
- `운전면허 자격 소지자(제1종 또는 제2종)` — 놓침 [] / 잘못 ['제1종/CERT', '제2종/CERT']
- `) ① 전기 또는 ICT분야 산업기사 이상 ② 감리원 자격(중급 이상) ③ 정보통신 기술자 경력수첩(중급 이` — 놓침 [] / 잘못 ['산업기사/CERT']
- `해당분야의 학사학위 소지자(졸업예정자 포함) 또는 전문학사 졸업 후 2년이상 해당분야 경력이 있는 자` — 놓침 [] / 잘못 ['2년/EXP']
- `IT 사업관리·컨설팅` — 놓침 [] / 잘못 ['IT 사업관리/SKILL', '컨설팅/SKILL']
- `(사기업 문장 비공개)` — 놓침 ['Multimodal/SKILL'] / 잘못 ['Multimodal policy/SKILL']
- `(사기업 문장 비공개)` — 놓침 ['Multi-Agent/SKILL'] / 잘못 []
- `(사기업 문장 비공개)` — 놓침 ['VLM/SKILL'] / 잘못 ['VLM Fine-tuning/SKILL', '프롬프트/SKILL']
- `(사기업 문장 비공개)` — 놓침 [] / 잘못 ['AI/SKILL', 'Computer Vision/SKILL', 'Machine Learning/SKILL']
- `(사기업 문장 비공개)` — 놓침 ['필터링/SKILL'] / 잘못 []
- `(사기업 문장 비공개)` — 놓침 ['경력 2년 이상/EXP'] / 잘못 ['경력/EXP', '2년 이상/EXP']
- `(사기업 문장 비공개)` — 놓침 [] / 잘못 ['API/SKILL']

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