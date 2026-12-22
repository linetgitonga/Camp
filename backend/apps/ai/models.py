import uuid

from django.db import models

from apps.core.tenant_context import TenantModel


class AiAuditLog(TenantModel):
    id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey("accounts.User", on_delete=models.RESTRICT)
    module = models.CharField(max_length=50)
    action_type = models.CharField(max_length=50)
    input_hash = models.CharField(max_length=64)
    output_hash = models.CharField(max_length=64)
    model_version = models.CharField(max_length=50)
    prompt_version = models.CharField(max_length=50, null=True, blank=True)
    human_reviewed = models.BooleanField(default=False)
    human_reviewer = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="ai_reviews"
    )
    human_reviewed_at = models.DateTimeField(null=True, blank=True)
    correlation_id = models.UUIDField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "ai_audit_log"


class SentimentAnalysisBatch(TenantModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source = models.CharField(max_length=100)
    uploaded_by = models.ForeignKey("accounts.User", on_delete=models.RESTRICT)
    status = models.CharField(max_length=20, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "sentiment_batches"


class SentimentResult(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    batch = models.ForeignKey(SentimentAnalysisBatch, on_delete=models.CASCADE)
    text_hash = models.CharField(max_length=64)
    sentiment_label = models.CharField(max_length=20)
    confidence = models.FloatField()
    themes = models.JSONField(default=list)

    class Meta:
        db_table = "sentiment_results"
