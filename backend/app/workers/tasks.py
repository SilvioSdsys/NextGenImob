"""
Tasks Celery para Lead Engine.
Re-exporta assign_lead_to_roulette e notify_manager_no_roulette para o webhook.
"""
from app.workers.roulette_tasks import assign_lead_to_roulette, notify_manager_no_roulette

__all__ = ["assign_lead_to_roulette", "notify_manager_no_roulette"]
