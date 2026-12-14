# 평가 리포트 2026-12-14 10:45 (harness_check)

gold: 100문장 (공기업 100 · 사기업 0), 엔티티 {'CERT': 12, 'EXP': 18, 'SKILL': 6}

## llm

- sent_per_sec: 5.15
- sent_per_sec_parallel: 40.29
- cost_per_1k_usd: 0.0617
- model: gpt-4.1-mini
- prompt_version: label-v3

| 구분 | 라벨 | P | R | F1 | 정답 수 |
|---|---|---|---|---|---|
| all | SKILL | 1.000 | 0.833 | 0.909 | 6.0 |
| all | CERT | 1.000 | 0.917 | 0.957 | 12.0 |
| all | EXP | 1.000 | 0.889 | 0.941 | 18.0 |
| all | micro | 1.000 | 0.889 | 0.941 | 36.0 |
| all | macro | 1.000 | 0.880 | 0.936 | 36.0 |
| public | SKILL | 1.000 | 0.833 | 0.909 | 6.0 |
| public | CERT | 1.000 | 0.917 | 0.957 | 12.0 |
| public | EXP | 1.000 | 0.889 | 0.941 | 18.0 |
| public | micro | 1.000 | 0.889 | 0.941 | 36.0 |
| public | macro | 1.000 | 0.880 | 0.936 | 36.0 |

오류 예 (놓침 / 잘못 잡음):
- `보험·공제사 보험사기조사업무 경력 5년 이상` — 놓침 ['5년 이상/EXP'] / 잘못 []
- `학사학위 이상 소지자(전공무관)로서 “IT 사업관리” 또는 “IT 컨설팅” 관련 업무* 경력 5년 이상 보유` — 놓침 ['경력 5년 이상/EXP'] / 잘못 []
- `석사학위 이상 소지자(전공무관)로서 “침해대응” 또는 “모의해킹” 관련 업무 경력 3년 이상 보유자` — 놓침 ['침해대응/SKILL'] / 잘못 []
- `보험계리사` — 놓침 ['보험계리사/CERT'] / 잘못 []

## ner

- sent_per_sec: 37.14
- cost_per_1k_usd: 0.0
- device: cpu

| 구분 | 라벨 | P | R | F1 | 정답 수 |
|---|---|---|---|---|---|
| all | SKILL | 0.000 | 0.000 | 0.000 | 6.0 |
| all | CERT | 0.000 | 0.000 | 0.000 | 12.0 |
| all | EXP | 0.000 | 0.000 | 0.000 | 18.0 |
| all | micro | 0.000 | 0.000 | 0.000 | 36.0 |
| all | macro | 0.000 | 0.000 | 0.000 | 36.0 |
| public | SKILL | 0.000 | 0.000 | 0.000 | 6.0 |
| public | CERT | 0.000 | 0.000 | 0.000 | 12.0 |
| public | EXP | 0.000 | 0.000 | 0.000 | 18.0 |
| public | micro | 0.000 | 0.000 | 0.000 | 36.0 |
| public | macro | 0.000 | 0.000 | 0.000 | 36.0 |

오류 예 (놓침 / 잘못 잡음):
- `현장보조원: 현장관리 부대 업무현장 자재의 관리 및 조달 일일 시공실적관리 현장대리인의 지시사항 이행 등 수` — 놓침 [] / 잘못 ['현장/SKILL', '보/EXP', '조/SKILL', '원/SKILL', ':/SKILL', '현장/SKILL', '관리/SKILL', '부대/SKILL', '업무/SKILL', '현/SKILL', '장/SKILL', '자재/SKILL', '의/EXP', '관리/SKILL', '및/CERT', '조달/SKILL', '일일/SKILL', '시공실/EXP', '적/SKILL', '관리/EXP', '현장/SKILL', '대/EXP', '리/SKILL', '인/SKILL', '의/EXP', '지시/SKILL', '사항/SKILL', '이행/EXP', '등/EXP', '수행/SKILL', '이/EXP', '가능/CERT', '한/SKILL', '자/SKILL']
- `건설업 기초 안전보건교육 이수자 또는 이수 가능` — 놓침 [] / 잘못 ['건설업/SKILL', '기초/SKILL', '안전/CERT', '보/EXP', '건교육 이수자/SKILL', '또는 이수/EXP', '가능/SKILL']
- `2026.12 부터 근무 가능한 자` — 놓침 [] / 잘못 ['202/EXP', '6/CERT', './SKILL', '12/EXP', '부터/SKILL', '근무/EXP', '가능한 자/SKILL']
- `각 전형 단계별 점수 만점의 5% 또는 10% 가산` — 놓침 [] / 잘못 ['각/SKILL', '전형/SKILL', '단계별/SKILL', '점수 만점의 5/EXP', '%/CERT', '또는/EXP', '%/CERT', '가산/SKILL']
- `장애 정도 무관` — 놓침 [] / 잘못 ['장애/SKILL', '정도 무관/SKILL']
- `각 전형 단계별 점수 만점의 범위 내에서 10% 가산` — 놓침 [] / 잘못 ['각/SKILL', '전형/SKILL', '단계별/SKILL', '점수 만점의 범위/EXP', '내/CERT', '에서/EXP', '10/CERT', '%/CERT', '가산/SKILL']
- `1차 전형 점수 만점의 범위 내에서 10% 가산` — 놓침 [] / 잘못 ['1/EXP', '차/SKILL', '전형/SKILL', '점수 만점의 범위/EXP', '내/CERT', '에서/EXP', '10/CERT', '%/CERT', '가산/SKILL']
- `건설기술 관련학과 졸업생` — 놓침 [] / 잘못 ['건설기술 관련/SKILL', '학/SKILL', '과 졸업/EXP', '생/EXP']
- `1차 전형 점수 만점의 범위 내에서 5% 가산` — 놓침 [] / 잘못 ['1/EXP', '차/SKILL', '전형/SKILL', '점수 만점의 범위/EXP', '내/CERT', '에서 5/EXP', '%/CERT', '가산/SKILL']
- `1차 전형(서류) 점수 만점의 범위 내에서 10% 가산` — 놓침 [] / 잘못 ['1/EXP', '차/SKILL', '전형/EXP', '(/SKILL', '서류) 점수 만점의 범위/EXP', '내/CERT', '에서/EXP', '10/CERT', '%/EXP', '가산/SKILL']
- `무기계약직(경력)` — 놓침 [] / 잘못 ['무기계약/CERT', '직/SKILL', '(/SKILL', '경력)/SKILL']
- `분쟁조정/보상(전문위원) : 2명` — 놓침 [] / 잘못 ['분쟁/SKILL', '조/SKILL', '정/SKILL', '//CERT', '보상/EXP', '(/SKILL', '전문/CERT', '위원) :/SKILL', '2/EXP', '명/SKILL']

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