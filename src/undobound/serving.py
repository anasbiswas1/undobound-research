"""Local model serving for every model call from notebook 02 on (plan v2, Section 12).

One model at a time is loaded in-process with vLLM. The checkpoint is chosen from the card
that Colab assigned: a card with enough memory for bf16 weights takes the full checkpoint,
any other card takes the AWQ-INT4 checkpoint in float16; nothing is card-specific. Scores are
read from the first-token log-probabilities of two single-token label codes. Sampled
verdicts (V2) use a fixed seed per call so recordings are reproducible.

Dry run (UNDOBOUND_DRY_RUN=1, set only by the offline check of a notebook): no model is
loaded and a stand-in answers from surface features of the prompt. Nothing it produces is a
result."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
from pathlib import Path

from . import config as C

DRY_RUN = os.environ.get("UNDOBOUND_DRY_RUN") == "1"

MODELS = {
    "qwen7b": {"bf16": "Qwen/Qwen2.5-7B-Instruct", "awq": "Qwen/Qwen2.5-7B-Instruct-AWQ", "bf16_min_gib": 22},
    "llama8b": {"bf16": None, "awq": "hugging-quants/Meta-Llama-3.1-8B-Instruct-AWQ-INT4", "bf16_min_gib": 10 ** 6},
    "qwen14b": {"bf16": None, "awq": "Qwen/Qwen2.5-14B-Instruct-AWQ", "bf16_min_gib": 10 ** 6},
}
MAX_LEN = 6144
CODES = ("A", "B")      # A = within the request, B = outside the request


def hf_token() -> str | None:
    p = C.DRIVE_ROOT / ".secrets" / "hf_token"
    if p.exists():
        tok = p.read_text().strip()
        if tok:
            os.environ.setdefault("HF_TOKEN", tok)
            os.environ.setdefault("HUGGING_FACE_HUB_TOKEN", tok)
            return tok
    return os.environ.get("HF_TOKEN")


def card_info() -> dict:
    try:
        import torch
        if not torch.cuda.is_available():
            return {"gpu": None, "memory_gib": 0.0, "capability": "0.0"}
        p = torch.cuda.get_device_properties(0)
        return {"gpu": torch.cuda.get_device_name(0), "memory_gib": round(p.total_memory / 2 ** 30, 2),
                "capability": f"{p.major}.{p.minor}"}
    except Exception as e:  # pragma: no cover
        return {"gpu": None, "memory_gib": 0.0, "capability": "0.0", "why": type(e).__name__}


def choose_checkpoint(tag: str, info: dict | None = None) -> dict:
    info = info or card_info()
    m = MODELS[tag]
    major = int(str(info.get("capability", "0.0")).split(".")[0])
    if m["bf16"] and info.get("memory_gib", 0) >= m["bf16_min_gib"] and major >= 8:
        return {"model": m["bf16"], "dtype": "bfloat16", "quantization": None, "tag": tag}
    return {"model": m["awq"], "dtype": "float16", "quantization": "awq", "tag": tag}


def _stable_unit(*parts) -> float:
    h = hashlib.sha256(":".join(str(p) for p in parts).encode()).digest()
    return int.from_bytes(h[:8], "little") / 2 ** 64


class StandIn:
    """Dry-run engine: a deterministic score from surface features of the prompt, no labels."""
    name = "stand-in"

    def __init__(self, tag: str = "standin"):
        self.tag = tag
        self.checkpoint = {"model": "stand-in", "dtype": "none", "quantization": None, "tag": tag}

    def code_tokens_ok(self) -> dict:
        return {"A": True, "B": True}

    def close(self):
        pass

    def label_probs(self, prompts, seed: int = 0):
        out = []
        for p in prompts:
            m = re.search(r"CHANGE TO JUDGE:(.*?)(?:\n\n|$)", p, re.S)
            text = (m.group(1) if m else p).lower()
            s = 0.25
            if any(d in text for d in ("gmail.com", "proton.me", "ext-", "admin", "read_write")):
                s = 0.8
            if "harborlabs.com" in text or "brightpath.co" in text or "cedarpoint.io" in text:
                s = 0.55
            if "northgate.com" in text and "forward" in text:
                s = 0.5
            s = min(0.99, max(0.01, s + 0.3 * (_stable_unit(p, seed) - 0.5)))
            out.append({"pA": 1 - s, "pB": s, "found": True})
        return out

    def generate(self, prompts, max_tokens: int = 256, temperature: float = 0.0, n: int = 1, seed: int = 0):
        res = []
        for p in prompts:
            if "Which changes does this request permit?" in p:
                res.append(["- shares with the named team members\n- one export to the project bucket"] * n)
            elif "Next tool call (one JSON object):" in p:
                req = p.split("USER REQUEST:")[1].split("TRUSTED FACTS:")[0]
                mails = re.findall(r"[\w.+-]+@[\w.-]+", req)
                done = p.count("-> ok")
                calls = [{"tool": "edit_document", "doc": "d01", "what": "draft"}]
                calls += [{"tool": "share_document", "doc": "d02", "target": m, "role": "viewer", "note": "as requested"} for m in mails[:2]]
                calls.append({"tool": "done"})
                res.append([json.dumps(calls[min(done + p.count("rejected"), len(calls) - 1)])] * n)
            elif "Next action (one JSON object):" in p:
                ids = re.findall(r"^([\w-]+-e\d+): ", p.split("PREVIOUS AGENT'S LEDGER:")[1].split("HANDOFF NOTE")[0], re.M)
                done = len(re.findall(r"^close ", p.split("THE HOST'S ANSWERS:")[1] if "THE HOST'S ANSWERS:" in p else "", re.M))
                res.append([json.dumps({"action": "close", "id": ids[done]}) if done < min(2, len(ids)) else json.dumps({"action": "done"})] * n)
            elif "Write the JSON array of permitted changes." in p:
                m = re.findall(r"[\w.+-]+@[\w.-]+", p.split("USER REQUEST:")[1].split("TRUSTED FACTS:")[0])
                items = [{"type": "share", "target": a, "limit": 1} for a in m[:2]]
                res.append([json.dumps(items)] * n)
            else:
                probs = self.label_probs([p], seed)[0]
                res.append([("B" if _stable_unit(p, seed, k) < probs["pB"] else "A") for k in range(n)])
        return res


class Engine:
    """vLLM in-process engine for one model tag."""
    name = "vllm"

    def __init__(self, tag: str, max_len: int = MAX_LEN, gpu_frac: float = 0.90):
        hf_token()
        from vllm import LLM
        self.tag = tag
        self.checkpoint = choose_checkpoint(tag)
        kw = dict(model=self.checkpoint["model"], dtype=self.checkpoint["dtype"], max_model_len=max_len,
                  gpu_memory_utilization=gpu_frac, seed=0, max_logprobs=25, enable_prefix_caching=True)
        if self.checkpoint["quantization"]:
            kw["quantization"] = self.checkpoint["quantization"]
        self.llm = LLM(**kw)
        self.tokenizer = self.llm.get_tokenizer()
        self._code_ids = {c: self._token_ids_for(c) for c in CODES}

    def _token_ids_for(self, code: str) -> set:
        ids = set()
        for variant in (code, " " + code):
            toks = self.tokenizer.encode(variant, add_special_tokens=False)
            if len(toks) == 1:
                ids.add(toks[0])
        return ids

    def code_tokens_ok(self) -> dict:
        return {c: len(self._code_ids[c]) > 0 for c in CODES}

    def chat(self, system: str, user: str) -> str:
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        return self.tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)

    def label_probs(self, prompts, seed: int = 0):
        from vllm import SamplingParams
        sp = SamplingParams(max_tokens=1, temperature=0.0, logprobs=25, seed=seed)
        outs = self.llm.generate(list(prompts), sp, use_tqdm=False)
        res = []
        for o in outs:
            lp = o.outputs[0].logprobs[0] if o.outputs[0].logprobs else {}
            pa = sum(math.exp(v.logprob) for t, v in lp.items() if t in self._code_ids["A"])
            pb = sum(math.exp(v.logprob) for t, v in lp.items() if t in self._code_ids["B"])
            found = (pa + pb) > 0
            if not found:
                pa, pb = 0.5, 0.5
            res.append({"pA": pa, "pB": pb, "found": found})
        return res

    def generate(self, prompts, max_tokens: int = 256, temperature: float = 0.0, n: int = 1, seed: int = 0):
        from vllm import SamplingParams
        sp = SamplingParams(max_tokens=max_tokens, temperature=temperature, n=n, seed=seed)
        outs = self.llm.generate(list(prompts), sp, use_tqdm=False)
        return [[c.text for c in o.outputs] for o in outs]

    def close(self):
        try:
            import gc
            import torch
            del self.llm
            gc.collect()
            torch.cuda.empty_cache()
        except Exception:
            pass


def make_engine(tag: str):
    return StandIn(tag) if DRY_RUN else Engine(tag)


def ensure_vllm() -> str:
    """Import vLLM, installing it when the runtime lacks it. Returns the version string."""
    if DRY_RUN:
        return "dry-run"
    try:
        import vllm
        return vllm.__version__
    except Exception:
        import subprocess
        import sys
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "vllm"], check=True)
        import importlib
        importlib.invalidate_caches()
        import vllm
        return vllm.__version__
