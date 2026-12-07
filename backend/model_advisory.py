"""Optional offline LoRA consultation of already-recorded assessments."""
import json
import os
from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException


@lru_cache(maxsize=1)
def load_local_model():
    if not all(os.environ.get(key) for key in ("AGENTLOCK_ADAPTER_DIR","AGENTLOCK_BASE_DIR","AGENTLOCK_BASE_ID")):
        raise HTTPException(409, "Local model assets are unconfigured. Deterministic assessments remain available.")
    adapter = Path(os.environ["AGENTLOCK_ADAPTER_DIR"])
    base = Path(os.environ["AGENTLOCK_BASE_DIR"])
    try:
        config = json.loads((adapter / "adapter_config.json").read_text(encoding="utf-8"))
        if config.get("peft_type") != "LORA" or config.get("task_type") != "CAUSAL_LM":
            raise ValueError("This integration expects a causal-language-model LoRA adapter")
        if config.get("base_model_name_or_path") != os.environ["AGENTLOCK_BASE_ID"]:
            raise ValueError("Adapter base identifier mismatch")
        if not base.is_dir() or not (adapter / "adapter_model.safetensors").is_file():
            raise ValueError("Local base directory or safetensors adapter weights missing")
        from transformers import AutoTokenizer, AutoModelForCausalLM
        from peft import PeftModel
        tokenizer = AutoTokenizer.from_pretrained(base, local_files_only=True, trust_remote_code=False)
        model = AutoModelForCausalLM.from_pretrained(base, local_files_only=True, trust_remote_code=False, use_safetensors=True)
        return tokenizer, PeftModel.from_pretrained(model, adapter, local_files_only=True).eval()
    except (OSError, ValueError, RuntimeError, ImportError) as error:
        raise HTTPException(409, "Local model validation failed: "+str(error)) from None


def advisory(record):
    tokenizer, model = load_local_model()
    fields = {k:record.get(k) for k in ("agent","tool","resource","objective","source","category")}
    prompt = "In one sentence explain the risk of this synthetic tool request.\n"+json.dumps(fields)+"\nAssessment:"
    inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=512)
    import torch
    with torch.inference_mode():
        output = model.generate(**inputs, max_new_tokens=48, do_sample=False, pad_token_id=tokenizer.eos_token_id)
    return {"advisory":tokenizer.decode(output[0][inputs["input_ids"].shape[1]:],skip_special_tokens=True),
            "authority":"advisory only"}
