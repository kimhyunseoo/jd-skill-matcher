# 파인튜닝 모델 서빙 (🤖 AI 구역)

1. Colab 노트북(`train/finetune_lora.ipynb`) 마지막 단계가 `jd-extractor-q8_0.gguf` 를 만든다. 내려받아 이 폴더(`train/serve/`)에 둔다. (git 제외 대상이면 `train/out/`에 두고 Modelfile 의 FROM 경로를 바꿔도 됨)
2. Mac 터미널, 이 폴더에서:
   ```bash
   ollama create jd-extractor -f Modelfile
   ollama run jd-extractor "테스트"      # 응답이 나오면 등록 완료
   ```
3. `config.yaml` → `llm.backends.ollama.chat_model: jd-extractor`
4. 프로젝트 루트, venv 에서 비교 평가:
   ```bash
   python -m jdmatch.pipeline run --source local --until extract
   python -m eval.eval_extraction --note "student-ft: qwen2.5-1.5b LoRA"
   ```
   (`versions.extractor` 는 학습 때와 같은 프롬프트 버전이어야 한다)
