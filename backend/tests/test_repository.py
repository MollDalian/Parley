"""Tests for the database layer (repository)."""

from __future__ import annotations

import asyncio

from app import repository


def test_title_from_short_message() -> None:
    assert repository.title_from_message("  Hello   world ") == "Hello world"


def test_title_from_long_message() -> None:
    title = repository.title_from_message("x" * 100)

    assert title.endswith("…")
    assert len(title) <= repository.TITLE_LENGTH + 1


def test_title_from_empty_message() -> None:
    assert repository.title_from_message("   \n  ") == repository.DEFAULT_TITLE


def test_create_and_fetch_conversation(db_factory) -> None:
    async def scenario() -> None:
        async with db_factory() as session:
            conversation = await repository.create_conversation(
                session, title="Coffee", model="llama3.2"
            )
            fetched = await repository.get_conversation(session, conversation.id)

            assert conversation.id
            assert fetched is not None
            assert fetched.title == "Coffee"
            assert fetched.model == "llama3.2"
            assert fetched.pinned is False

    asyncio.run(scenario())


def test_conversation_without_title_gets_default(db_factory) -> None:
    async def scenario() -> None:
        async with db_factory() as session:
            conversation = await repository.create_conversation(session)
            assert conversation.title == repository.DEFAULT_TITLE

    asyncio.run(scenario())


def test_list_sorts_pinned_first(db_factory) -> None:
    async def scenario() -> None:
        async with db_factory() as session:
            await repository.create_conversation(session, title="Regular")
            pinned_conversation = await repository.create_conversation(session, title="Pinned")
            await repository.update_conversation(session, pinned_conversation.id, pinned=True)

            titles = [
                conversation.title for conversation in await repository.list_conversations(session)
            ]

            assert titles[0] == "Pinned"

    asyncio.run(scenario())


def test_search_on_title_and_message_content(db_factory) -> None:
    async def scenario() -> None:
        async with db_factory() as session:
            await repository.create_conversation(session, title="Coffee in Utrecht")
            other = await repository.create_conversation(session, title="Something else")
            await repository.add_message(session, other.id, "user", "Tell me about espresso")

            by_title = await repository.list_conversations(session, search="coffee")
            by_message = await repository.list_conversations(session, search="espresso")
            nothing = await repository.list_conversations(session, search="tea")

            assert [conversation.title for conversation in by_title] == ["Coffee in Utrecht"]
            assert [conversation.title for conversation in by_message] == ["Something else"]
            assert nothing == []

    asyncio.run(scenario())


def test_list_paginates(db_factory) -> None:
    async def scenario() -> None:
        async with db_factory() as session:
            for number in range(3):
                await repository.create_conversation(session, title=f"Conversation {number}")

            first = await repository.list_conversations(session, limit=2)
            second = await repository.list_conversations(session, limit=2, offset=2)

            assert len(first) == 2
            assert len(second) == 1

    asyncio.run(scenario())


def test_update_unknown_conversation_returns_none(db_factory) -> None:
    async def scenario() -> None:
        async with db_factory() as session:
            assert (
                await repository.update_conversation(session, "does-not-exist", title="x") is None
            )

    asyncio.run(scenario())


def test_updating_only_title_keeps_pin(db_factory) -> None:
    async def scenario() -> None:
        async with db_factory() as session:
            conversation = await repository.create_conversation(session, title="Old")

            updated = await repository.update_conversation(session, conversation.id, title="New")

            assert updated is not None
            assert updated.title == "New"
            assert updated.pinned is False

    asyncio.run(scenario())


def test_delete_is_soft_delete(db_factory) -> None:
    async def scenario() -> None:
        async with db_factory() as session:
            conversation = await repository.create_conversation(session, title="Get rid of it")

            assert await repository.delete_conversation(session, "does-not-exist") is False
            assert await repository.delete_conversation(session, conversation.id) is True

            assert await repository.get_conversation(session, conversation.id) is None
            assert await repository.list_conversations(session) == []

    asyncio.run(scenario())


def test_add_and_read_messages(db_factory) -> None:
    async def scenario() -> None:
        async with db_factory() as session:
            conversation = await repository.create_conversation(session)
            assert await repository.has_messages(session, conversation.id) is False

            await repository.add_message(session, conversation.id, "user", "Hi")
            await repository.add_message(
                session, conversation.id, "assistant", "Hello", stopped=True
            )

            messages = await repository.list_messages(session, conversation.id)

            assert await repository.has_messages(session, conversation.id) is True
            assert [message.role for message in messages] == ["user", "assistant"]
            assert messages[1].stopped is True

    asyncio.run(scenario())


def test_message_for_unknown_conversation_is_not_linked(db_factory) -> None:
    """The foreign key does not fail hard; the row is still added."""

    async def scenario() -> None:
        async with db_factory() as session:
            message = await repository.add_message(session, "does-not-exist", "user", "Hi")
            assert message.conversation_id == "does-not-exist"

    asyncio.run(scenario())


def test_detail_loads_messages(db_factory) -> None:
    async def scenario() -> None:
        async with db_factory() as session:
            conversation = await repository.create_conversation(session, title="Detail")
            await repository.add_message(session, conversation.id, "user", "Hi")

            detail = await repository.get_conversation_with_messages(session, conversation.id)

            assert detail is not None
            assert len(detail.messages) == 1
            assert (
                await repository.get_conversation_with_messages(session, "does-not-exist") is None
            )

    asyncio.run(scenario())


def test_export_as_markdown_and_json(db_factory) -> None:
    async def scenario() -> None:
        async with db_factory() as session:
            conversation = await repository.create_conversation(session, title="Coffee")
            await repository.add_message(session, conversation.id, "user", "Hi")
            await repository.add_message(session, conversation.id, "assistant", "Hello there")

            detail = await repository.get_conversation_with_messages(session, conversation.id)
            assert detail is not None

            markdown = repository.as_markdown(detail)
            data = repository.as_json(detail)

            assert markdown.startswith("# Coffee")
            assert "**You:**" in markdown
            assert "**AI:**" in markdown
            assert data["title"] == "Coffee"
            assert [message["role"] for message in data["messages"]] == ["user", "assistant"]
            assert data["messages"][1]["content"] == "Hello there"

    asyncio.run(scenario())


def test_delete_last_answer(db_factory) -> None:
    async def scenario() -> None:
        async with db_factory() as session:
            conversation = await repository.create_conversation(session)

            # No messages: nothing to delete.
            assert await repository.delete_last_answer(session, conversation.id) is False

            await repository.add_message(session, conversation.id, "user", "Hi")
            # The last message is from the user: it stays.
            assert await repository.delete_last_answer(session, conversation.id) is False

            await repository.add_message(session, conversation.id, "assistant", "Hello")
            assert await repository.delete_last_answer(session, conversation.id) is True

            messages = await repository.list_messages(session, conversation.id)
            assert [message.role for message in messages] == ["user"]

    asyncio.run(scenario())
