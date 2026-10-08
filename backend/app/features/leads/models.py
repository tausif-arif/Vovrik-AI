"""Lead, Outcome, and Feedback Database Models.

Entities:
---------
1. Lead:
   - Structured customer enquiry, booking/appointment request, or RFQ.
   - Tied to `tenant_id` and optional originating `conversation_id`.
   - Tracks lifecycle: new -> contacted -> qualified -> won/lost/spam.
2. LeadEvent:
   - High-intent visitor interactions (call button, WhatsApp click, enquiry submit, handoff).
   - Provides conversion attribution between conversational turns and real-world deals.
3. Feedback:
   - Visitor sentiment ratings (1 to 5 stars), category tags, and optional comments.
   - Tracks review status in the operator queue for continuous agent evaluation.
"""

from __future__ import annotations

from app.models.outcomes import Feedback, Lead, LeadEvent

__all__ = [
    "Lead",
    "LeadEvent",
    "Feedback",
]
