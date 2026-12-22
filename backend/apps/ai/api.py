from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import HasAction
from apps.ai.models import AiAuditLog
from apps.ai.ollama import OllamaClient


class AiViewSet(viewsets.ViewSet):
    permission_classes = [HasAction]
    required_action = "contact.read"
    action_permission_map = {
        "analyze": "contact.read",
        "generate": "contact.write",
        "audit": "contact.read",
    }

    @action(detail=False, methods=["post"])
    def analyze(self, request):
        from apps.ai.models import SentimentAnalysisBatch, SentimentResult
        from apps.core.tenant_context import get_current_tenant

        texts = request.data.get("texts", [])
        source = request.data.get("source", "upload")
        try:
            out = OllamaClient().analyze_sentiment(texts)
        except RuntimeError as exc:
            return Response({"error": str(exc)}, status=503)
        tid = get_current_tenant()
        batch = SentimentAnalysisBatch.objects.create(
            tenant_id=tid, source=source, uploaded_by=request.user, status="done"
        )
        for row in out:
            SentimentResult.objects.create(
                batch=batch,
                text_hash=row["text_hash"],
                sentiment_label=row["label"],
                confidence=row["confidence"],
                themes=row.get("themes", []),
            )
        return Response({"batch_id": str(batch.id), "results": out})

    @action(detail=False, methods=["post"])
    def generate(self, request):
        from apps.core.tenant_context import get_current_tenant

        prompt = request.data.get("prompt", "")
        module = request.data.get("module", "content_gen")
        try:
            out = OllamaClient().generate_content(
                prompt,
                user=request.user,
                tenant_id=get_current_tenant() or getattr(request.user, "tenant_id", None),
                module=module,
            )
        except RuntimeError as exc:
            return Response({"error": str(exc)}, status=503)
        return Response(out)

    @action(detail=False, methods=["get"])
    def audit(self, request):
        rows = AiAuditLog.objects.unscoped().all().order_by("-created_at")[:50]
        return Response(
            [{"id": r.id, "module": r.module, "human_reviewed": r.human_reviewed} for r in rows]
        )
