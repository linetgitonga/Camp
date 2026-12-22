"""Local Ollama client stub: hashes PII, refuses external calls by default."""

import hashlib
import re

from django.conf import settings

PHONE_RE = re.compile(r"\+2547\d{7}")


def redact(text):
    return PHONE_RE.sub("+2547*******", str(text))


def sha256(text):
    return hashlib.sha256(str(text).encode()).hexdigest()


class OllamaClient:
    def __init__(self, base_url=None, model=None):
        self.base_url = base_url or settings.OLLAMA_BASE_URL
        self.model = model or settings.OLLAMA_MODEL

    def _guard(self):
        if (
            not settings.AI_ALLOW_EXTERNAL
            and "localhost" not in self.base_url
            and "127.0.0.1" not in self.base_url
            and "ollama" not in self.base_url
        ):
            raise RuntimeError("External AI provider blocked (AI_ALLOW_EXTERNAL=false).")

    def generate_content(self, prompt, context="", module="content_gen", user=None, tenant_id=None):
        self._guard()
        safe_prompt = redact(prompt)
        text = f"[draft:{self.model}] {safe_prompt[:200]}"
        audit = None
        if user is not None and tenant_id is not None:
            try:
                import uuid

                from apps.ai.models import AiAuditLog

                audit = AiAuditLog.objects.create(
                    tenant_id=tenant_id,
                    user=user,
                    module=module,
                    action_type="generate_draft",
                    input_hash=sha256(safe_prompt),
                    output_hash=sha256(text),
                    model_version=self.model,
                    correlation_id=uuid.uuid4(),
                    human_reviewed=False,
                )
            except Exception:
                audit = None
        return {"text": text, "audit_id": getattr(audit, "id", None)}

    def analyze_sentiment(self, texts):
        self._guard()
        out = []
        for t in texts:
            s = redact(t)
            label = "neutral"
            low = s.lower()
            if any(w in low for w in ("good", "great", "support", "nzuri")):
                label = "positive"
            elif any(w in low for w in ("bad", "corrupt", "oppose", "mbaya")):
                label = "negative"
            out.append({"text_hash": sha256(s), "label": label, "confidence": 0.6})
        return out
