"""
CF1 — OCR module.

Phase 1: stub (returns the image URL as placeholder text with low confidence).
Phase 2: TrOCR (microsoft/trocr-base-handwritten) via HuggingFace Transformers.
         Uncomment the Phase 2 block and install transformers + torch.
"""

from __future__ import annotations

OCR_CONFIDENCE_THRESHOLD = 0.6


def run_ocr(image_url: str) -> dict:
    """
    Returns {"text": str, "confidence": float, "needs_review": bool}.
    Phase 1 stub — always flags for manual review.
    """
    # --- Phase 2: TrOCR ---
    # from transformers import TrOCRProcessor, VisionEncoderDecoderModel
    # from PIL import Image
    # import requests, torch
    #
    # processor = TrOCRProcessor.from_pretrained("microsoft/trocr-base-handwritten")
    # model = VisionEncoderDecoderModel.from_pretrained("microsoft/trocr-base-handwritten")
    # image = Image.open(requests.get(image_url, stream=True).raw).convert("RGB")
    # pixel_values = processor(images=image, return_tensors="pt").pixel_values
    # with torch.no_grad():
    #     generated_ids = model.generate(pixel_values)
    # text = processor.batch_decode(generated_ids, skip_special_tokens=True)[0]
    # confidence = 0.75  # TrOCR doesn't expose token-level confidence natively
    # return {"text": text, "confidence": confidence, "needs_review": confidence < OCR_CONFIDENCE_THRESHOLD}

    return {
        "text": "",
        "confidence": 0.0,
        "needs_review": True,
        "note": "Phase 1 stub — install Phase 2 ML dependencies to enable TrOCR",
    }
