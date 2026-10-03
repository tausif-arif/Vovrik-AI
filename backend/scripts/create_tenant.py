import asyncio
import argparse
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from passlib.context import CryptContext
import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from app.config import get_settings
from app.models.tenant import Tenant, User, TenantMember

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

async def create_tenant(email: str, password: str, business_name: str):
    settings = get_settings()
    engine = create_async_engine(settings.database_url)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with async_session() as session:
        # Create user
        user = User(
            email=email,
            password_hash=get_password_hash(password),
            is_internal_admin=False
        )
        session.add(user)
        await session.flush()
        
        # Create tenant
        tenant = Tenant(
            name=business_name,
            settings={
                "business_name": business_name,
                "persona_name": "AI Guide",
                "branding": {
                    "primary_color": "#1f2937",
                    "bg_color": "#ffffff"
                }
            }
        )
        session.add(tenant)
        await session.flush()
        
        # Link user to tenant as owner
        member = TenantMember(
            tenant_id=tenant.id,
            user_id=user.id,
            role="owner"
        )
        session.add(member)
        
        await session.commit()
        
        print(f"✅ Created tenant '{business_name}' and user '{email}'.")
        print(f"Tenant ID: {tenant.id}")
        print(f"Widget Key: {tenant.public_key}")

def main():
    parser = argparse.ArgumentParser(description="Create a new tenant and owner user.")
    parser.add_argument("--email", required=True, help="Owner email")
    parser.add_argument("--password", required=True, help="Owner password")
    parser.add_argument("--name", required=True, help="Business name")
    
    args = parser.parse_args()
    asyncio.run(create_tenant(args.email, args.password, args.name))

if __name__ == "__main__":
    main()
