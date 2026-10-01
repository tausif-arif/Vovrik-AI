"""Seed a tenant with content and index it for retrieval.

Two jobs in one script because they are always needed together: content that is not
indexed cannot be found by vector search, and an index with no content behind it is
unverifiable. Running them separately invites seeding content and forgetting the
second half.

Safe to re-run. `ingest_document` is idempotent on a checksum of the text, so the
same content is never stored twice, and re-indexing the same document replaces its
vectors rather than adding to them.

    python -m scripts.seed_knowledge --tenant acme --file ./acme.txt
    python -m scripts.seed_knowledge --tenant acme --demo
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from sqlalchemy import select

from app.config import get_settings
from app.db.rls import set_bypass_rls
from app.db.session import dispose_engine, get_session_factory, init_engine
from app.integrations.embeddings import build_embedding_client
from app.integrations.vector_store import build_vector_store
from app.models.tenant import Tenant
from app.services import ingest

DEMO_DOCUMENT = """Acme Motors — Frequently Asked Questions

Do you sell electric cars?
Yes. We stock the Mondeo EV in two trims, the standard range and the long range. The
long range is rated at 340 miles. Both are available for test drives at our showroom
in Kowloon, and we deliver anywhere in Hong Kong.

What is the price of the Mondeo EV?
The standard range starts at HK$298,000 and the long range at HK$342,000. Prices
include the first service. Monthly finance is available from HK$6,400 a month with a
20% deposit over five years.

Do you buy used cars?
Yes. We take used Mondeo and Mk4 vehicles in part exchange. Bring the vehicle, the
service history and your registration document. We value a car on the spot, usually
within an hour of arriving.

How long does a service take?
A routine service takes about two hours if you book ahead, and same day if you do not.
Services booked before 9am are usually ready by noon. We lend you a car for the
duration of longer work.

What is the battery warranty?
The traction battery is warranted for eight years or 100,000 miles, whichever comes
first. The warranty covers manufacturing defects and loss of capacity below the
specified range, and it is transferable to the next owner.

Do you offer home charging installation?
Yes. We install home chargers in most Kowloon and New Territories buildings. There is
a government rebate of HK$15,000 and we handle the application. Installation takes
about four hours including the electrical inspection.

Can I test drive without an appointment?
Walk-ins are welcome but you will probably wait. Booking online a day ahead means the
car is ready and charged for you when you arrive.

What are your opening hours?
We are open Monday to Saturday from 9am to 6pm, and Sunday from 11am to 4pm. The
service department closes half an hour before the showroom on weekdays.
"""


def _read_file(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return handle.read()


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", required=True, help="tenant slug")
    parser.add_argument("--file", help="a text file to ingest")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="ingest the built-in demo FAQ for a car dealership",
    )
    parser.add_argument("--title", help="document title (defaults to the filename)")
    parser.add_argument(
        "--no-index", action="store_true", help="store content but skip vector indexing"
    )
    args = parser.parse_args()

    if not args.demo and not args.file:
        parser.error("pass --file or --demo")

    if args.file:
        # to_thread keeps a blocking read off the event loop. Trivial for a one-shot
        # CLI script, but it costs nothing and keeps the async function honest.
        text = await asyncio.to_thread(_read_file, args.file)
        title = args.title or args.file.rsplit("/", 1)[-1]
    else:
        text = DEMO_DOCUMENT
        title = args.title or "Frequently Asked Questions"

    settings = get_settings()
    init_engine(settings)

    async with get_session_factory()() as session:
        # Bypass: this is an operator script, not a tenant-scoped request, and there
        # is no visitor whose tenant could be set.
        await set_bypass_rls(session)
        tenant = (
            await session.execute(select(Tenant).where(Tenant.slug == args.tenant))
        ).scalar_one_or_none()
        if tenant is None:
            print(f"tenant {args.tenant!r} not found", file=sys.stderr)
            return 1

        document, created = await ingest.ingest_document(
            session, tenant.id, title, text
        )
        chunks = len(ingest.chunk_text(text))
        print(f"tenant      {tenant.slug} ({tenant.id})")
        print(f"document    {document.id} {'created' if created else 'already present'}")
        print(f"chunks      {chunks}")

        indexed = 0
        if not args.no_index:
            if not settings.pinecone_api_key:
                print("indexing    skipped: PINECONE_API_KEY is not set")
            else:
                embeddings = build_embedding_client(settings)
                vectors = await build_vector_store(settings)
                try:
                    indexed = await ingest.index_chunks(
                        session, tenant.id, document, embeddings, vectors
                    )
                    namespace = vectors.namespace(str(tenant.id))
                    print(f"indexed     {indexed} chunks into namespace {namespace}")
                except Exception as exc:
                    # Content is already stored and lexically searchable, so this is a
                    # degradation rather than a failure worth aborting over.
                    print(f"indexing    failed: {type(exc).__name__}: {exc}")
                finally:
                    await embeddings.aclose()
                    await vectors.aclose()

        await session.commit()

    await dispose_engine()
    return 0 if (created or indexed) else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

