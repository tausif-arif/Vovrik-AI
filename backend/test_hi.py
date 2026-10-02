import asyncio
import uuid
from langchain_core.messages import HumanMessage
from app.agent.graph import graph
from app.config import get_settings
from app.db.session import init_engine, get_session_factory
from app.llm.factory import create_llm_router
from app.agent.state import MemorySummary
from sqlalchemy import select
from app.models.tenant import Tenant
from app.db.rls import set_bypass_rls

async def main():
    settings = get_settings()
    init_engine(settings)
    factory = get_session_factory()
    llm_router = create_llm_router(settings)

    async with factory() as session:
        await set_bypass_rls(session)
        t = (await session.execute(select(Tenant).where(Tenant.slug == "namsai"))).scalar_one_or_none()
        
        initial_state = {
            "tenant_id": str(t.id),
            "session_id": str(uuid.uuid4()),
            "tenant_config": t.settings,
            "messages": [HumanMessage(content="hi")],
            "memory": MemorySummary(),
            "tool_results": [],
            "steps_this_turn": 0,
            "zero_results_streak": 0,
        }
        
        config = {
            "configurable": {
                "session": session,
                "tenant_id": str(t.id),
                "embeddings": None,
                "vectors": None,
                "llm": llm_router,
            }
        }
        try:
            res = await graph.ainvoke(initial_state, config=config)
            print("SUCCESS")
        except Exception as e:
            import traceback
            traceback.print_exc()

asyncio.run(main())
