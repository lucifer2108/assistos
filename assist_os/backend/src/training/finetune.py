"""
ASSIST OS — Fine-Tuning Stack (Step 10)
Manages fine-tuning pipelines: Axolotl, Unsloth, LLaMA-Factory.
Reads episodic memory logs and submits training jobs.
"""
import os
import json
import asyncio
import subprocess
from pathlib import Path
from datetime import datetime

TRAINING_DIR = Path(os.getenv("TRAINING_DIR", "./training_data"))
OUTPUT_DIR = Path(os.getenv("MODEL_OUTPUT_DIR", "./fine_tuned_models"))


def _ensure_dirs():
    TRAINING_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ── Dataset Export ────────────────────────────────────────────────────────────
async def export_episodic_memory_to_jsonl(
    collection: str = "episodic",
    output_file: str = "training_data.jsonl",
) -> dict:
    """
    Exports episodic memory from ChromaDB into JSONL format
    suitable for fine-tuning (instruction-input-output triplets).
    """
    _ensure_dirs()
    from src.memory.retrieval import _collection

    try:
        col = _collection(collection)
        results = col.get(limit=10_000)
        docs = results.get("documents", [])
        metas = results.get("metadatas", [])

        output_path = TRAINING_DIR / output_file
        count = 0

        with open(output_path, "w", encoding="utf-8") as f:
            for doc, meta in zip(docs, metas):
                source = meta.get("source", "unknown")
                if "Goal:" in doc and "Code:" in doc:
                    parts = doc.split("\n", 2)
                    record = {
                        "instruction": parts[0].replace("Goal: ", ""),
                        "input": "",
                        "output": doc,
                        "source": source,
                    }
                    f.write(json.dumps(record) + "\n")
                    count += 1

        return {
            "exported": count,
            "output_path": str(output_path),
            "collection": collection,
        }
    except Exception as e:
        return {"error": str(e)}


# ── Axolotl Fine-Tuning ───────────────────────────────────────────────────────
def generate_axolotl_config(
    base_model: str = "mistralai/Mistral-7B-v0.1",
    dataset_path: str = "training_data/training_data.jsonl",
    output_dir: str = "fine_tuned_models/axolotl_output",
) -> dict:
    """Generates an Axolotl YAML training configuration."""
    config = {
        "base_model": base_model,
        "model_type": "MistralForCausalLM",
        "tokenizer_type": "AutoTokenizer",
        "load_in_8bit": True,
        "load_in_4bit": False,
        "datasets": [{"path": dataset_path, "type": "alpaca"}],
        "output_dir": output_dir,
        "sequence_len": 2048,
        "sample_packing": True,
        "eval_sample_packing": False,
        "pad_to_sequence_len": True,
        "adapter": "lora",
        "lora_r": 16,
        "lora_alpha": 32,
        "lora_dropout": 0.05,
        "lora_target_modules": ["q_proj", "v_proj"],
        "gradient_accumulation_steps": 4,
        "micro_batch_size": 2,
        "num_epochs": 3,
        "optimizer": "adamw_bnb_8bit",
        "lr_scheduler": "cosine",
        "learning_rate": 0.0002,
        "train_on_inputs": False,
        "wandb_project": "assist-os-finetune",
        "bf16": False,
        "fp16": True,
    }
    _ensure_dirs()
    config_path = TRAINING_DIR / "axolotl_config.yml"
    import yaml
    try:
        with open(config_path, "w") as f:
            yaml.dump(config, f, default_flow_style=False)
    except ImportError:
        with open(config_path, "w") as f:
            f.write(str(config))
    return {"config_path": str(config_path), "config": config}


async def run_axolotl_training(config_path: str) -> dict:
    """Submits an Axolotl training job as a background subprocess."""
    try:
        proc = await asyncio.create_subprocess_exec(
            "accelerate", "launch", "-m", "axolotl.cli.train", config_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=3600)
        return {
            "success": proc.returncode == 0,
            "stdout": stdout.decode()[:2000],
            "stderr": stderr.decode()[:1000],
        }
    except asyncio.TimeoutError:
        return {"success": False, "error": "Training timed out after 1 hour"}
    except FileNotFoundError:
        return {"success": False, "error": "Axolotl not installed. pip install axolotl"}


# ── Unsloth Fine-Tuning ───────────────────────────────────────────────────────
def generate_unsloth_script(
    model_name: str = "unsloth/llama-3-8b-bnb-4bit",
    dataset_path: str = "training_data/training_data.jsonl",
    output_dir: str = "fine_tuned_models/unsloth_output",
    epochs: int = 3,
) -> dict:
    """
    Generates a self-contained Unsloth fine-tuning Python script.
    Unsloth is 2x faster and uses 60% less VRAM than standard training.
    """
    _ensure_dirs()
    script = f'''"""
ASSIST OS — Unsloth Fine-Tuning Script (auto-generated)
Run: python training_data/unsloth_finetune.py
"""
from unsloth import FastLanguageModel
from datasets import load_dataset
from trl import SFTTrainer
from transformers import TrainingArguments
import torch

model, tokenizer = FastLanguageModel.from_pretrained(
    model_name="{model_name}",
    max_seq_length=2048,
    dtype=None,
    load_in_4bit=True,
)

model = FastLanguageModel.get_peft_model(
    model,
    r=16, target_modules=["q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj"],
    lora_alpha=16, lora_dropout=0, bias="none", use_gradient_checkpointing="unsloth",
    random_state=42,
)

dataset = load_dataset("json", data_files="{dataset_path}", split="train")

trainer = SFTTrainer(
    model=model,
    tokenizer=tokenizer,
    train_dataset=dataset,
    dataset_text_field="output",
    max_seq_length=2048,
    args=TrainingArguments(
        per_device_train_batch_size=2,
        gradient_accumulation_steps=4,
        warmup_steps=5,
        num_train_epochs={epochs},
        learning_rate=2e-4,
        fp16=not torch.cuda.is_bf16_supported(),
        bf16=torch.cuda.is_bf16_supported(),
        logging_steps=1,
        optim="adamw_8bit",
        output_dir="{output_dir}",
        save_strategy="epoch",
    ),
)

trainer.train()
model.save_pretrained("{output_dir}/lora_adapter")
tokenizer.save_pretrained("{output_dir}/lora_adapter")
print("✅ Unsloth fine-tuning complete. Adapter saved to {output_dir}/lora_adapter")
'''
    script_path = TRAINING_DIR / "unsloth_finetune.py"
    with open(script_path, "w", encoding="utf-8") as f:
        f.write(script)
    return {"script_path": str(script_path), "model": model_name, "epochs": epochs}


# ── LLaMA-Factory Jobs ────────────────────────────────────────────────────────
async def submit_llama_factory_job(
    model: str = "llama3",
    stage: str = "sft",
    dataset: str = "training_data/training_data.jsonl",
) -> dict:
    """
    Submits a LLaMA-Factory LoRA training job.
    Requires: pip install llamafactory
    """
    try:
        proc = await asyncio.create_subprocess_exec(
            "llamafactory-cli", "train",
            "--model_name_or_path", model,
            "--stage", stage,
            "--do_train", "True",
            "--dataset", dataset,
            "--finetuning_type", "lora",
            "--lora_rank", "16",
            "--output_dir", str(OUTPUT_DIR / f"llamafactory_{model}_{stage}"),
            "--num_train_epochs", "3",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=7200)
        return {"success": proc.returncode == 0, "stdout": stdout.decode()[:2000]}
    except FileNotFoundError:
        return {"success": False, "error": "LLaMA-Factory not installed. pip install llamafactory"}
    except asyncio.TimeoutError:
        return {"success": False, "error": "Job timed out"}
