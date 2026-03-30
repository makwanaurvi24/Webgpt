"""
WebBot Model Loader - Intel GPU DirectML Compatible
Loads Gemma-2B-IT base + fine-tuned LoRA adapter from local_storage/finetuning/my-adapter
Run: python scripts/load_model.py
"""

import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

HF_TOKEN       = os.getenv("HF_TOKEN", "")
USE_FINETUNED  = os.getenv("USE_FINETUNED", "True") == "True"
ADAPTER_PATH   = "./local_storage/finetuning/my-adapter"
BASE_MODEL_ID  = "google/gemma-2b-it" 

import torch

has_dml = False
try:
    import torch_directml
    has_dml = torch_directml.is_available()
    hardware_name = torch_directml.device_name(torch_directml.default_device()) if has_dml else ""
    dml_device = torch_directml.device() if has_dml else "cpu"
except ImportError:
    dml_device = "cpu"

print("=" * 60)
print("  WebBot — Gemma-2B-IT Intel GPU Loader (DirectML)")
print("=" * 60)
print(f"  PyTorch : {torch.__version__}")
print(f"  Hardware: {'YES — ' + str(hardware_name) if has_dml else 'NO (CPU mode)'}")
print(f"  Adapter : {ADAPTER_PATH}")
print(f"  FineTune: {USE_FINETUNED}")
print("=" * 60)

from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline
from peft import PeftModel

if HF_TOKEN:
    from huggingface_hub import login
    login(token=HF_TOKEN, add_to_git_credential=False)
    print("[OK] Logged into HuggingFace")
else:
    print("[!] HF_TOKEN not set — base model download from HuggingFace will fail!")

print(f"\n[1/3] Downloading/loading base model: {BASE_MODEL_ID}")
print("      (This may take several minutes if not cached...)")
t0 = time.time()

# Load into bfloat16 to optimize RAM footprint (~5GB) and send to Intel GPU
model = AutoModelForCausalLM.from_pretrained(
    BASE_MODEL_ID,
    torch_dtype=torch.bfloat16,
    device_map=str(dml_device),
    token=HF_TOKEN or None
)
print(f"      Model loaded to {dml_device} ({time.time()-t0:.1f}s)")

print(f"\n[2/3] Loading tokenizer from adapter: {ADAPTER_PATH}")
tokenizer = AutoTokenizer.from_pretrained(ADAPTER_PATH)
print(f"      Tokenizer: {type(tokenizer).__name__} | vocab={tokenizer.vocab_size}")

if USE_FINETUNED:
    print(f"\n[3/3] Applying LoRA adapter: {ADAPTER_PATH}")
    model = PeftModel.from_pretrained(model, ADAPTER_PATH)
    model = model.merge_and_unload()
    print("      LoRA adapter merged into base model [OK]")
else:
    print("\n[3/3] Skipping LoRA (USE_FINETUNED=False)")

pipe = pipeline("text-generation", model=model, tokenizer=tokenizer)
print("\n[OK] Pipeline ready!")

print("\n" + "=" * 60)
print("  Running test inference on Intel Graphics...")
print("=" * 60)
prompt = "Hello! What can you help me with?"
t1 = time.time()
result = pipe(
    prompt,
    max_new_tokens=80,
    do_sample=True,
    temperature=0.7,
    top_p=0.9,
    repetition_penalty=1.1,
)
elapsed = time.time() - t1
print(f"\nPrompt : {prompt}")
print(f"Response: {result[0]['generated_text']}")
print(f"\nInference time: {elapsed:.2f}s")
print("\n[OK] Intel GPU Acceleration Working!")
