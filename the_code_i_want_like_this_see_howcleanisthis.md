# app/features/integrations/whatsapp_routes.py
import httpx
from app.features.chat.service import ChatService
from app.features.tenants.repository import TenantRepository
@router.post("/webhook")
async def handle_whatsapp_message(request: Request):
    payload = await request.json()
    
    # 1. Parse Meta's webhook structure
    entry = payload.get("entry", [])[0]
    change = entry.get("changes", [])[0]["value"]
    
    # Ignore delivery receipts or read ticks; only handle user messages
    if "messages" not in change:
        return {"status": "ok"}
        
    message_data = change["messages"][0]
    customer_phone = message_data["from"]       # e.g., "14155552671"
    user_text = message_data["text"]["body"]     # e.g., "Do you have size 10 shoes?"
    phone_number_id = change["metadata"]["phone_number_id"]
    # 2. Identify the business (tenant) by phone_number_id
    tenant = await TenantRepository.get_tenant_by_whatsapp_id(phone_number_id)
    # 3. Use customer phone as session_id!
    # (Notice: This calls your EXISTING chat service!)
    ai_reply = await ChatService.process_message(
        tenant_id=tenant.id,
        session_id=customer_phone,   # Phone number becomes session_id
        message_text=user_text,
        channel="whatsapp"
    )
    # 4. Send the reply back to the customer's WhatsApp via Meta API
    async with httpx.AsyncClient() as client:
        await client.post(
            f"https://graph.facebook.com/v20.0/{phone_number_id}/messages",
            headers={"Authorization": f"Bearer {tenant.whatsapp_access_token}"},
            json={
                "messaging_product": "whatsapp",
                "to": customer_phone,
                "type": "text",
                "text": {"body": ai_reply}
            }
        )
    return {"status": "ok"}
