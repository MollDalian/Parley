"""Tests voor de databaselaag (repository)."""

from __future__ import annotations

import asyncio

from app import repository


def test_titel_uit_bericht_kort() -> None:
    assert repository.titel_uit_bericht("  Hallo   wereld ") == "Hallo wereld"


def test_titel_uit_bericht_lang() -> None:
    titel = repository.titel_uit_bericht("x" * 100)

    assert titel.endswith("…")
    assert len(titel) <= repository.TITEL_LENGTE + 1


def test_titel_uit_bericht_leeg() -> None:
    assert repository.titel_uit_bericht("   \n  ") == repository.STANDAARD_TITEL


def test_gesprek_aanmaken_en_ophalen(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as sessie:
            gesprek = await repository.create_conversation(sessie, title="Koffie", model="llama3.2")
            opgehaald = await repository.get_conversation(sessie, gesprek.id)

            assert gesprek.id
            assert opgehaald is not None
            assert opgehaald.title == "Koffie"
            assert opgehaald.model == "llama3.2"
            assert opgehaald.pinned is False

    asyncio.run(scenario())


def test_gesprek_zonder_titel_krijgt_standaardtitel(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as sessie:
            gesprek = await repository.create_conversation(sessie)
            assert gesprek.title == repository.STANDAARD_TITEL

    asyncio.run(scenario())


def test_lijst_sorteert_gepind_eerst(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as sessie:
            await repository.create_conversation(sessie, title="Gewoon")
            gepind = await repository.create_conversation(sessie, title="Gepind")
            await repository.update_conversation(sessie, gepind.id, pinned=True)

            titels = [gesprek.title for gesprek in await repository.list_conversations(sessie)]

            assert titels[0] == "Gepind"

    asyncio.run(scenario())


def test_zoeken_op_titel_en_berichtinhoud(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as sessie:
            await repository.create_conversation(sessie, title="Koffie in Utrecht")
            ander = await repository.create_conversation(sessie, title="Iets anders")
            await repository.add_message(sessie, ander.id, "user", "Vertel over espresso")

            op_titel = await repository.list_conversations(sessie, zoek="koffie")
            op_bericht = await repository.list_conversations(sessie, zoek="espresso")
            niets = await repository.list_conversations(sessie, zoek="thee")

            assert [gesprek.title for gesprek in op_titel] == ["Koffie in Utrecht"]
            assert [gesprek.title for gesprek in op_bericht] == ["Iets anders"]
            assert niets == []

    asyncio.run(scenario())


def test_lijst_pagineert(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as sessie:
            for nummer in range(3):
                await repository.create_conversation(sessie, title=f"Gesprek {nummer}")

            eerste = await repository.list_conversations(sessie, limiet=2)
            tweede = await repository.list_conversations(sessie, limiet=2, offset=2)

            assert len(eerste) == 2
            assert len(tweede) == 1

    asyncio.run(scenario())


def test_wijzigen_van_onbekend_gesprek_geeft_none(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as sessie:
            assert await repository.update_conversation(sessie, "bestaat-niet", title="x") is None

    asyncio.run(scenario())


def test_alleen_de_titel_wijzigen_laat_pin_staan(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as sessie:
            gesprek = await repository.create_conversation(sessie, title="Oud")

            bijgewerkt = await repository.update_conversation(sessie, gesprek.id, title="Nieuw")

            assert bijgewerkt is not None
            assert bijgewerkt.title == "Nieuw"
            assert bijgewerkt.pinned is False

    asyncio.run(scenario())


def test_verwijderen_is_soft_delete(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as sessie:
            gesprek = await repository.create_conversation(sessie, title="Weg ermee")

            assert await repository.delete_conversation(sessie, "bestaat-niet") is False
            assert await repository.delete_conversation(sessie, gesprek.id) is True

            assert await repository.get_conversation(sessie, gesprek.id) is None
            assert await repository.list_conversations(sessie) == []

    asyncio.run(scenario())


def test_berichten_toevoegen_en_teruglezen(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as sessie:
            gesprek = await repository.create_conversation(sessie)
            assert await repository.heeft_berichten(sessie, gesprek.id) is False

            await repository.add_message(sessie, gesprek.id, "user", "Hoi")
            await repository.add_message(sessie, gesprek.id, "assistant", "Hallo", stopped=True)

            berichten = await repository.list_messages(sessie, gesprek.id)

            assert await repository.heeft_berichten(sessie, gesprek.id) is True
            assert [bericht.role for bericht in berichten] == ["user", "assistant"]
            assert berichten[1].stopped is True

    asyncio.run(scenario())


def test_bericht_bij_onbekend_gesprek_wordt_niet_gekoppeld(db_fabriek) -> None:
    """De foreign key faalt niet hard; de rij wordt alsnog toegevoegd."""

    async def scenario() -> None:
        async with db_fabriek() as sessie:
            bericht = await repository.add_message(sessie, "bestaat-niet", "user", "Hoi")
            assert bericht.conversation_id == "bestaat-niet"

    asyncio.run(scenario())


def test_detail_laadt_de_berichten(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as sessie:
            gesprek = await repository.create_conversation(sessie, title="Detail")
            await repository.add_message(sessie, gesprek.id, "user", "Hoi")

            detail = await repository.get_conversation_met_berichten(sessie, gesprek.id)

            assert detail is not None
            assert len(detail.messages) == 1
            assert await repository.get_conversation_met_berichten(sessie, "bestaat-niet") is None

    asyncio.run(scenario())


def test_export_als_markdown_en_json(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as sessie:
            gesprek = await repository.create_conversation(sessie, title="Koffie")
            await repository.add_message(sessie, gesprek.id, "user", "Hoi")
            await repository.add_message(sessie, gesprek.id, "assistant", "Hallo daar")

            detail = await repository.get_conversation_met_berichten(sessie, gesprek.id)
            assert detail is not None

            markdown = repository.als_markdown(detail)
            data = repository.als_json(detail)

            assert markdown.startswith("# Koffie")
            assert "**Jij:**" in markdown
            assert "**AI:**" in markdown
            assert data["title"] == "Koffie"
            assert [bericht["role"] for bericht in data["messages"]] == ["user", "assistant"]
            assert data["messages"][1]["content"] == "Hallo daar"

    asyncio.run(scenario())


def test_laatste_antwoord_verwijderen(db_fabriek) -> None:
    async def scenario() -> None:
        async with db_fabriek() as sessie:
            gesprek = await repository.create_conversation(sessie)

            # Geen berichten: niets te verwijderen.
            assert await repository.verwijder_laatste_antwoord(sessie, gesprek.id) is False

            await repository.add_message(sessie, gesprek.id, "user", "Hoi")
            # Laatste bericht is van de gebruiker: blijft staan.
            assert await repository.verwijder_laatste_antwoord(sessie, gesprek.id) is False

            await repository.add_message(sessie, gesprek.id, "assistant", "Hallo")
            assert await repository.verwijder_laatste_antwoord(sessie, gesprek.id) is True

            berichten = await repository.list_messages(sessie, gesprek.id)
            assert [bericht.role for bericht in berichten] == ["user"]

    asyncio.run(scenario())
