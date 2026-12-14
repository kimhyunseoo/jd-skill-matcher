"""학습된 NER 로드·추론 (로컬 CPU). 모델 폴더: models/ner/ (Colab ner_model.zip 압축 해제)

    from jdskill.ner.predict import NerModel
    m = NerModel()                         # models/ner
    m.predict(["Python, SQL 가능자 우대"])   # → [[{start,end,label,text}, ...]]

[개념] 추론은 학습의 반대 방향: 토큰마다 가장 점수가 높은 태그(argmax)를 고르고,
B-/I- 가 이어지는 토큰들을 offset_mapping 으로 원문 문자 구간으로 되돌린다.
"""
from __future__ import annotations

from pathlib import Path

from ..config import ROOT, load_config
from ..labeling.spans import bio_to_spans
from .postprocess import clean

DEFAULT_DIR = ROOT / "models" / "ner"


def ensure_model(model_dir: Path = DEFAULT_DIR) -> Path:
    """모델 폴더가 비어 있으면 config.yaml deploy.model_url(GitHub Release zip)에서 받아 푼다 (D-025)."""
    if (model_dir / "config.json").exists():
        return model_dir
    import io
    import zipfile

    import httpx

    url = load_config().get("deploy", {}).get("model_url")
    if not url:
        raise FileNotFoundError(f"{model_dir} 에 모델이 없고 config.yaml deploy.model_url 도 없습니다.")
    with httpx.Client(follow_redirects=True, timeout=600) as c:
        data = c.get(url).raise_for_status().content
    model_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for m in z.infolist():
            name = Path(m.filename).name  # zip 안 폴더 구조와 무관하게 파일만 꺼낸다
            if name and not m.is_dir():
                (model_dir / name).write_bytes(z.read(m))
    return model_dir


class NerModel:
    def __init__(self, model_dir: Path | str = DEFAULT_DIR, max_len: int = 128):
        import torch
        from transformers import AutoModelForTokenClassification, AutoTokenizer

        self.torch = torch
        model_dir = ensure_model(Path(model_dir))
        self.tok = AutoTokenizer.from_pretrained(str(model_dir))
        self.model = AutoModelForTokenClassification.from_pretrained(str(model_dir)).eval()
        self.id2label = self.model.config.id2label
        self.max_len = max_len

    def predict(self, texts: list[str], batch_size: int = 32, postprocess: bool = True) -> list[list[dict]]:
        out: list[list[dict]] = []
        for i in range(0, len(texts), batch_size):
            chunk = texts[i:i + batch_size]
            enc = self.tok(chunk, truncation=True, max_length=self.max_len, padding=True,
                           return_offsets_mapping=True, return_tensors="pt")
            offsets = enc.pop("offset_mapping").tolist()
            with self.torch.no_grad():
                pred = self.model(**enc).logits.argmax(-1).tolist()
            for text, offs, ids, mask in zip(chunk, offsets, pred, enc["attention_mask"].tolist()):
                tags = [self.id2label[t] if m else "O" for t, m in zip(ids, mask)]
                spans = bio_to_spans([tuple(o) for o in offs], tags)
                spans = [s | {"text": text[s["start"]:s["end"]]} for s in spans]
                out.append(clean(text, spans) if postprocess else spans)
        return out
