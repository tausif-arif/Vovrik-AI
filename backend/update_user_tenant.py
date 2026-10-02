import asyncio
from sqlalchemy import select, update
from app.db.session import create_engine, create_session_factory
from app.db.rls import set_bypass_rls
from app.config import get_settings
from app.models.tenant import Tenant
from app.models.identity import User, Membership

async def main():
    settings = get_settings()
    engine = create_engine(settings)
    factory = create_session_factory(engine)
    async with factory() as session:
        await set_bypass_rls(session)
        
        namsai = (await session.execute(select(Tenant).where(Tenant.slug == 'namsai'))).scalar_one_or_none()
        demo_user = (await session.execute(select(User).where(User.email == 'demo@example.com'))).scalar_one_or_none()
        
        if namsai and demo_user:
            # Update their membership to point to the namsai tenant
            membership = (await session.execute(select(Membership).where(Membership.user_id == demo_user.id))).scalar_one_or_none()
            if membership:
                membership.tenant_id = namsai.id
                await session.commit()
                print(f"Updated membership for {demo_user.email} to tenant {namsai.slug}")
            else:
                session.add(Membership(user_id=demo_user.id, tenant_id=namsai.id, role="owner"))
                await session.commit()
                print(f"Created membership for {demo_user.email} to tenant {namsai.slug}")

asyncio.run(main())
