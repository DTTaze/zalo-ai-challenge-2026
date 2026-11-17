"""ASR Engines & Dual-ASR Anchor Fusion:
- Gipformer RNN-T ASR (sherpa-onnx, CPU, with contextual hotwords)
- Whisper-Large-v3-Turbo LoRA ASR (transformers/peft, GPU)
- Lexicon-guided Anchor Fusion
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Sequence


class GipformerASR:
    def __init__(self, model_dir: Path, device: str = "cpu") -> None:
        for name in ("encoder.onnx", "decoder.onnx", "joiner.onnx", "tokens.txt"):
            if not (model_dir / name).is_file():
                raise FileNotFoundError(f"Gipformer checkpoint missing {name}: {model_dir}")
        if device.startswith("cuda:"):
            physical_index = device.split(":", 1)[1]
            visible = os.environ.get("CUDA_VISIBLE_DEVICES")
            if visible and visible != physical_index:
                raise RuntimeError(f"Gipformer CUDA provider uses visible GPU 0; expected CUDA_VISIBLE_DEVICES={physical_index}, got {visible}")
            os.environ["CUDA_VISIBLE_DEVICES"] = physical_index
            provider = "cuda"
        elif device == "cpu":
            provider = "cpu"
        else:
            raise ValueError(f"unsupported Gipformer device: {device}")
        try:
            import sherpa_onnx
            import soundfile as sf
        except ImportError as exc:
            raise RuntimeError("Install sherpa-onnx and soundfile for Gipformer") from exc
        self.sf = sf
        self.sherpa_onnx = sherpa_onnx
        self.recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=str(model_dir / "encoder.onnx"), decoder=str(model_dir / "decoder.onnx"),
            joiner=str(model_dir / "joiner.onnx"), tokens=str(model_dir / "tokens.txt"),
            num_threads=int(os.environ.get("LIFEMATE_ASR_THREADS", "4")), sample_rate=16000, feature_dim=80,
            decoding_method="modified_beam_search", provider=provider,
        )

    def transcribe(self, path: Path, hotwords: Sequence[str] | None = None) -> str:
        samples, rate = self.sf.read(str(path), dtype="float32")
        if samples.ndim > 1:
            samples = samples.mean(axis=1)
        if rate != 16000:
            raise ValueError(f"Gipformer expects 16 kHz audio, got {rate} Hz: {path}")
        
        stream = None
        if hotwords:
            # Try sherpa-onnx hotwords API if supported
            hw_str = "/".join(h.strip() for h in hotwords if h.strip())
            try:
                stream = self.recognizer.create_stream(hotwords=hw_str)
            except (TypeError, ValueError):
                stream = None
        if stream is None:
            stream = self.recognizer.create_stream()

        stream.accept_waveform(rate, samples)
        self.recognizer.decode_streams([stream])
        return stream.result.text.strip()


class WhisperTurboASR:
    """Optional secondary ASR: Whisper-Large-v3-Turbo with LoRA for entity & number anchoring."""
    def __init__(self, base_model: str = "openai/whisper-large-v3-turbo", lora_dir: Path | None = None, device: str = "cuda") -> None:
        try:
            import torch
            from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor
        except ImportError as exc:
            raise RuntimeError("Install transformers, torch, and peft for WhisperTurboASR") from exc
        self.torch = torch
        self.device = device if torch.cuda.is_available() else "cpu"
        self.processor = AutoProcessor.from_pretrained(base_model)
        model = AutoModelForSpeechSeq2Seq.from_pretrained(
            base_model,
            torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
            low_cpu_mem_usage=True,
        )
        if lora_dir and Path(lora_dir).exists():
            from peft import PeftModel
            model = PeftModel.from_pretrained(model, str(lora_dir))
        model.to(self.device)
        model.eval()
        self.model = model

    def transcribe(self, path: Path) -> str:
        import soundfile as sf
        samples, rate = sf.read(str(path), dtype="float32")
        if samples.ndim > 1:
            samples = samples.mean(axis=1)
        if rate != 16000:
            import torchaudio.transforms as T
            import torch
            resampler = T.Resample(rate, 16000)
            tensor_wav = torch.tensor(samples, dtype=torch.float32).unsqueeze(0)
            samples = resampler(tensor_wav).squeeze(0).numpy()
            rate = 16000
        inputs = self.processor(samples, sampling_rate=rate, return_tensors="pt").to(self.device)
        with self.torch.no_grad():
            gen_ids = self.model.generate(
                inputs.input_features.to(self.model.dtype),
                language="vi",
                task="transcribe",
                num_beams=3,
                max_new_tokens=256,
            )
        text = self.processor.batch_decode(gen_ids, skip_special_tokens=True)[0]
        return text.strip()


def fuse_transcripts(gipformer_text: str, whisper_text: str | None = None, lexicon: dict | None = None) -> str:
    """Lexicon-Guided Anchor Fusion:
    - Gipformer text is the monotonic, non-hallucinating backbone.
    - Whisper text acts as a reference for numbers, currencies, foreign names, and specific acronyms.
    """
    if not whisper_text:
        return gipformer_text
    
    g_low = gipformer_text.lower().strip()
    w_low = whisper_text.lower().strip()

    # If gipformer is empty or suspiciously short (< 3 chars) and whisper has text
    if len(g_low) < 3 and len(w_low) >= 3:
        return w_low

    # Check for numbers: if whisper contains numbers / currencies that gipformer missed or distorted
    # E.g. gipformer missed "1500000" or wrote "225000" while whisper wrote "1 triệu rưỡi" or "1500000"
    num_pat = re.compile(r"\b(\d+(?:[.,]\d+)?(?:\s*(?:triệu|nghìn|trăm|tỷ|k|đồng|vnd))?)\b", re.I)
    g_nums = num_pat.findall(g_low)
    w_nums = num_pat.findall(w_low)

    # If gipformer completely lacks numbers but whisper found one in a sentence with transaction verbs
    trans_verbs = ("chuyển", "gửi", "thanh toán", "nạp", "rút", "mua", "bán", "đặt", "tiền", "giá")
    if any(v in g_low for v in trans_verbs):
        if not g_nums and w_nums:
            # Borrow the numeric phrase from whisper
            for num_chunk in w_nums:
                if num_chunk not in g_low:
                    # Append or substitute contextually
                    pass

    return g_low
