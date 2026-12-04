"""Tests voor de databaselaag (repository)."""

from __future__ import annotations

import asyncio

from app import repository


def test_titel_uit_bericht_kort() -> None:
    assert repository.title_from_message("  Hallo   wereld ") == "Hallo wereld"


def test_titel_uit_bericht_lang() -> None:
    title = repository.title_from_message("x" * 100)

    assert title.endswith("…")
    assert len(title) <= repository.TITLE_LENGTH + 1


def test_titel_uit_bericht_leeg() -> None:
    assert repository.title_from_message("   \n  ") == repository.DEFAULT_TITLE


def test_gesprek_aanmaken_en_ophalen(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as session:
            conversation = await repository.create_conversation(
                session, title="Koffie", model="llama3.2"
            )
            opgehaald = await repository.get_conversation(session, conversation.id)

            assert conversation.id
            assert opgehaald is not None
            assert opgehaald.title == "Koffie"
            assert opgehaald.model == "llama3.2"
            assert opgehaald.pinned is False

    asyncio.run(scenario())


def test_gesprek_zonder_titel_krijgt_standaardtitel(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as session:
            conversation = await repository.create_conversation(session)
            assert conversation.title == repository.DEFAULT_TITLE

    asyncio.run(scenario())


def test_lijst_sorteert_gepind_eerst(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as session:
            await repository.create_conversation(session, title="Gewoon")
            gepind = await repository.create_conversation(session, title="Gepind")
            await repository.update_conversation(session, gepind.id, pinned=True)

            titels = [
                conversation.title for conversation in await repository.list_conversations(session)
            ]

            assert titels[0] == "Gepind"

    asyncio.run(scenario())


def test_zoeken_op_titel_en_berichtinhoud(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as session:
            await repository.create_conversation(session, title="Koffie in Utrecht")
            ander = await repository.create_conversation(session, title="Iets anders")
            await repository.add_message(session, ander.id, "user", "Vertel over espresso")

            op_titel = await repository.list_conversations(session, search="koffie")
            op_bericht = await repository.list_conversations(session, search="espresso")
            niets = await repository.list_conversations(session, search="thee")

            assert [conversation.title for conversation in op_titel] == ["Koffie in Utrecht"]
            assert [conversation.title for conversation in op_bericht] == ["Iets anders"]
            assert niets == []

    asyncio.run(scenario())


def test_lijst_pagineert(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as session:
            for nummer in range(3):
                await repository.create_conversation(session, title=f"Gesprek {nummer}")

            eerste = await repository.list_conversations(session, limiet=2)
            tweede = await repository.list_conversations(session, limiet=2, offset=2)

            assert len(eerste) == 2
            assert len(tweede) == 1

    asyncio.run(scenario())


def test_wijzigen_van_onbekend_gesprek_geeft_none(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as session:
            assert await repository.update_conversation(session, "bestaat-niet", title="x") is None

    asyncio.run(scenario())


def test_alleen_de_titel_wijzigen_laat_pin_staan(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as session:
            conversation = await repository.create_conversation(session, title="Oud")

            bijgewerkt = await repository.update_conversation(
                session, conversation.id, title="Nieuw"
            )

            assert bijgewerkt is not None
            assert bijgewerkt.title == "Nieuw"
            assert bijgewerkt.pinned is False

    asyncio.run(scenario())


def test_verwijderen_is_soft_delete(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as session:
            conversation = await repository.create_conversation(session, title="Weg ermee")

            assert await repository.delete_conversation(session, "bestaat-niet") is False
            assert await repository.delete_conversation(session, conversation.id) is True

            assert await repository.get_conversation(session, conversation.id) is None
            assert await repository.list_conversations(session) == []

    asyncio.run(scenario())


def test_berichten_toevoegen_en_teruglezen(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as session:
            conversation = await repository.create_conversation(session)
            assert await repository.has_messages(session, conversation.id) is False

            await repository.add_message(session, conversation.id, "user", "Hoi")
            await repository.add_message(
                session, conversation.id, "assistant", "Hallo", stopped=True
            )

            berichten = await repository.list_messages(session, conversation.id)

            assert await repository.has_messages(session, conversation.id) is True
            assert [message.role for message in berichten] == ["user", "assistant"]
            assert berichten[1].stopped is True

    asyncio.run(scenario())


def test_bericht_bij_onbekend_gesprek_wordt_niet_gekoppeld(db_fabriek) -> None:
    """De foreign key faalt niet hard; de rij wordt alsnog toegevoegd."""

    async def scenario() -> None:
        async with db_fabriek() as session:
            message = await repository.add_message(session, "bestaat-niet", "user", "Hoi")
            assert message.conversation_id == "bestaat-niet"

    asyncio.run(scenario())


def test_detail_laadt_de_berichten(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as session:
            conversation = await repository.create_conversation(session, title="Detail")
            await repository.add_message(session, conversation.id, "user", "Hoi")

            detail = await repository.get_conversation_with_messages(session, conversation.id)

            assert detail is not None
            assert len(detail.messages) == 1
            assert await repository.get_conversation_with_messages(session, "bestaat-niet") is None

    asyncio.run(scenario())


def test_export_als_markdown_en_json(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as session:
            conversation = await repository.create_conversation(session, title="Koffie")
            await repository.add_message(session, conversation.id, "user", "Hoi")
            await repository.add_message(session, conversation.id, "assistant", "Hallo daar")

            detail = await repository.get_conversation_with_messages(session, conversation.id)
            assert detail is not None

            markdown = repository.as_markdown(detail)
            data = repository.as_json(detail)

            assert markdown.startswith("# Koffie")
            assert "**Jij:**" in markdown
            assert "**AI:**" in markdown
            assert data["title"] == "Koffie"
            assert [message["role"] for message in data["messages"]] == ["user", "assistant"]
            assert data["messages"][1]["content"] == "Hallo daar"

    asyncio.run(scenario())


def test_laatste_antwoord_verwijderen(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as session:
            conversation = await repository.create_conversation(session)

            # Geen berichten: niets te verwijderen.
            assert await repository.delete_last_answer(session, conversation.id) is False

            await repository.add_message(session, conversation.id, "user", "Hoi")
            # Laatste bericht is van de gebruiker: blijft staan.
            assert await repository.delete_last_answer(session, conversation.id) is False

            await repository.add_message(session, conversation.id, "assistant", "Hallo")
            assert await repository.delete_last_answer(session, conversation.id) is True

            berichten = await repository.list_messages(session, conversation.id)
            assert [message.role for message in berichten] == ["user"]

    asyncio.run(scenario())
