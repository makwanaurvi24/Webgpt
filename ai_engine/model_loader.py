import os
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline
from peft import PeftModel

_pipeline = None

BASE_MODEL_ID = 'google/gemma-2b-it'
ADAPTER_PATH  = './local_storage/finetuning/my-adapter'

def get_custom_pipeline():
    global _pipeline

    if _pipeline is not None:
        return _pipeline

    USE_FINETUNED = os.getenv('USE_FINETUNED', 'False') == 'True'
    
    # Try loading DirectML for Intel GPU support
    try:
        import torch_directml
        has_dml = torch_directml.is_available()
        dml_device = torch_directml.device() if has_dml else "cpu"
    except ImportError:
        has_dml = False
        dml_device = "cpu"

    print(f'[model_loader] USE_FINETUNED={USE_FINETUNED}  DirectML_GPU={has_dml}')

    if has_dml:
        print('[model_loader] Loading model via Microsoft DirectML (Intel Graphics)...')
        model = AutoModelForCausalLM.from_pretrained(
            BASE_MODEL_ID,
            torch_dtype=torch.bfloat16,
            device_map=str(dml_device)
        )
    else:
        print('[model_loader] WARNING: No Intel GPU detected via DirectML – loading on CPU (slow).')
        model = AutoModelForCausalLM.from_pretrained(
            BASE_MODEL_ID,
            torch_dtype=torch.float32,
            device_map='cpu'
        )

    if USE_FINETUNED:
        print(f'[model_loader] Loading LoRA adapter from {ADAPTER_PATH}')
        model = PeftModel.from_pretrained(model, ADAPTER_PATH)
        tokenizer = AutoTokenizer.from_pretrained(ADAPTER_PATH)
    else:
        tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL_ID)

    _pipeline = pipeline('text-generation', model=model, tokenizer=tokenizer)
    print('[model_loader] Model pipeline ready.')
    return _pipeline

def is_model_loaded() -> bool:
    return _pipeline is not None
