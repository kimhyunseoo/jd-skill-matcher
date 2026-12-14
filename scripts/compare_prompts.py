"""같은 문장 묶음에 프롬프트·모델 설정을 바꿔 라벨링하고 차이를 본다 (하네스: 설정 비교).
실행: 프로젝트 루트, venv, .env(OPENAI_API_KEY)
    python scripts/compare_prompts.py label-v1:gpt-4o-mini label-v2:gpt-4.1-mini --n 60
결과: reports/label_trials/<prompt>_<model>.jsonl, 차이는 화면 출력
"""
import argparse, hashlib, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from openai import OpenAI
from jdskill.config import ROOT, secret
from jdskill.labeling.llm_label import PROMPT_DIR, label_batch, targets

ap = argparse.ArgumentParser()
ap.add_argument("configs", nargs="+")
ap.add_argument("--n", type=int, default=60)
a = ap.parse_args()
pool = sorted(targets(), key=lambda r: hashlib.md5(r["sent_id"].encode()).hexdigest())
sample = [r for r in pool if r["sector"] == "private"][: a.n // 2] + [r for r in pool if r["sector"] == "public"][: a.n // 2]
client = OpenAI(api_key=secret("OPENAI_API_KEY"), max_retries=5)
out_dir = ROOT / "reports" / "label_trials"
out_dir.mkdir(parents=True, exist_ok=True)
res = {}
for c in a.configs:
    pv, model = c.split(":")
    system = (PROMPT_DIR / f"{pv}.md").read_text(encoding="utf-8")
    rows, cost_in, cost_out = [], 0, 0
    for i in range(0, len(sample), 20):
        r, u = label_batch(client, model, system, sample[i:i + 20])
        rows += r; cost_in += u["in"]; cost_out += u["out"]
    (out_dir / f"{pv}_{model}.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows), encoding="utf-8")
    res[c] = {x["sent_id"]: [e["text"] + "/" + e["label"][0] for e in x["entities"]] for x in rows}
    n_ent = sum(len(v) for v in res[c].values())
    print(f"{c}: 엔티티 {n_ent} · 토큰 in {cost_in} out {cost_out}")
c1, c2 = a.configs[:2]
diff = [r for r in sample if res[c1][r["sent_id"]] != res[c2][r["sent_id"]]]
print(f"\n다른 문장 {len(diff)}/{len(sample)}")
for r in diff:
    print("-", r["text"][:70], f"\n   {c1}: {res[c1][r['sent_id']]}\n   {c2}: {res[c2][r['sent_id']]}")
