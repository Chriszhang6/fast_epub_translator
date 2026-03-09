import re
import torch
from transformers import MarianMTModel, MarianTokenizer, AutoModelForSeq2SeqLM, AutoTokenizer


class TranslatorEngine:
    """Local NMT translation engine supporting MarianMT and NLLB models."""

    def __init__(self):
        self.model = None
        self.tokenizer = None
        self.model_type = None
        self.device = self._best_device()

    @staticmethod
    def _best_device():
        if torch.cuda.is_available():
            return "cuda"
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return "mps"
        return "cpu"

    def load_model(self, model_type="marian"):
        if self.model_type == model_type and self.model is not None:
            return

        # Free previous model
        self.model = None
        self.tokenizer = None
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        if model_type == "marian":
            model_name = "Helsinki-NLP/opus-mt-en-zh"
            self.tokenizer = MarianTokenizer.from_pretrained(model_name)
            self.model = MarianMTModel.from_pretrained(model_name).to(self.device)
        elif model_type == "nllb":
            model_name = "facebook/nllb-200-distilled-600M"
            self.tokenizer = AutoTokenizer.from_pretrained(model_name)
            self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name).to(self.device)
        else:
            raise ValueError(f"Unsupported model type: {model_type}")

        self.model_type = model_type
        self.model.eval()

    def translate_batch(self, texts, batch_size=16):
        """Translate a flat list of texts in batches."""
        if not texts:
            return []

        results = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            inputs = self.tokenizer(
                batch,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=512,
            ).to(self.device)

            with torch.no_grad():
                if self.model_type == "nllb":
                    generated = self.model.generate(
                        **inputs,
                        forced_bos_token_id=self.tokenizer.convert_tokens_to_ids(
                            "zho_Hans"
                        ),
                        max_length=512,
                        num_beams=1,
                        do_sample=False,
                    )
                else:
                    generated = self.model.generate(
                        **inputs,
                        max_length=512,
                        num_beams=1,
                        do_sample=False,
                    )

            decoded = self.tokenizer.batch_decode(generated, skip_special_tokens=True)
            results.extend(decoded)

        return results

    def translate_texts(self, texts, batch_size=16, progress_callback=None):
        """Translate texts, splitting long ones into sentences first."""
        all_segments, mapping = self._prepare_segments(texts)

        if not all_segments:
            return list(texts)

        translated_segments = []
        total_batches = (len(all_segments) + batch_size - 1) // batch_size

        for i in range(0, len(all_segments), batch_size):
            batch = all_segments[i : i + batch_size]
            translated = self.translate_batch(batch, batch_size=len(batch))
            translated_segments.extend(translated)

            if progress_callback:
                batch_idx = i // batch_size + 1
                progress_callback(batch_idx, total_batches)

        return self._reconstruct(texts, translated_segments, mapping)

    @staticmethod
    def _prepare_segments(texts):
        """Split long texts into sentences for better translation quality."""
        all_segments = []
        mapping = []  # (text_index, start_in_segments, count)

        for i, text in enumerate(texts):
            if len(text) > 200:
                sentences = re.split(r"(?<=[.!?;:])\s+", text)
                sentences = [s for s in sentences if s.strip()]
                if not sentences:
                    sentences = [text]
            else:
                sentences = [text]

            mapping.append((i, len(all_segments), len(sentences)))
            all_segments.extend(sentences)

        return all_segments, mapping

    @staticmethod
    def _reconstruct(original_texts, translated_segments, mapping):
        """Map translated segments back to original text positions."""
        results = [""] * len(original_texts)
        for text_idx, start_idx, count in mapping:
            parts = translated_segments[start_idx : start_idx + count]
            results[text_idx] = "".join(parts)
        return results


# Global singleton
translator = TranslatorEngine()
