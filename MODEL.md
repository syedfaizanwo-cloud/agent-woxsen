# Analyzer assets and integration

The provided AgentLock_Adaption_Datasets.zip contained five JSONL files. All 5,000 rows parsed and contained nonempty enhanced_prompt and enhanced_completion strings.

| File | Rows | Distinct prompt strings within file |
|---|---:|---:|
| agent_cybersecurity_prompts.jsonl | 1000 | 1000 |
| agentlock_security_prompts.jsonl | 1000 | 998 |
| secure_agent_support_prompts.jsonl | 1000 | 1000 |
| agentlock_zero_trust_eval.jsonl | 1000 | 999 |
| agent_security_prompts.jsonl | 1000 | 1000 |

The completion is free text. File names and completion wording do not establish a class label. Deduplicate and independently label a held-out set before evaluating any trained classifier. The archive does not establish the base model, adapter rank, target modules or compatibility.

The demo runs with a local rule-based Analyzer. An optional operator-only POST /soc/advisory/{call_id} route consults an already installed, local causal-language-model LoRA adapter about a recorded decision. The result is advisory text. Configure AGENTLOCK_ADAPTER_DIR (containing adapter_config.json and adapter_model.safetensors), AGENTLOCK_BASE_DIR (local base model and tokenizer), and AGENTLOCK_BASE_ID (the independently verified base identifier). Install compatible torch, transformers and peft versions separately only after inspecting the actual files. Downloads, remote model code and training are disabled by this integration. The loader validates declared task, adapter type and base ID and delegates tensor compatibility checks to the local libraries. Confirm the exact base revision before enabling it. Model inference has not been validated with the team's private weights.
