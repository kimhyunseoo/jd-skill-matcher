"""학습된 NER 로드·추론 (로컬 CPU). 모델 폴더: models/ner/ (Colab ner_model.zip 압축 해제)

    from jdskill.ner.predict import NerModel
    m = NerModel()                         # models/ner
    m.predict(["Python, SQL 가능자 우대"])   # → [[{start,end,label,text}, ...]]

[개념] 추론은 학습의 반대 방향: 토큰마다 가장 점수가 높은 태그(argmax)를 고르고,
B-/I- 가 이어지는 토큰들을 offset_mapping 으로 원문 문자 구간으로 되돌린다.
"""
from __future__ import annotations

from pathlib import Path

from ..config import ROOT
from ..labeling.spans import bio_to_spans
from .postprocess import clean

DEFAULT_DIR = ROOT / "models" / "ner"


class NerModel:
    def __init__(self, model_dir: Path | str = DEFAULT_DIR, max_len: int = 128):
        import torch
        from transformers import AutoModelForTokenClassification, AutoTokenizer

        self.torch = torch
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
