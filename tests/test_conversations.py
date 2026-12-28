import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.conversations.store import ConversationStore


def _store(tmp):
    return ConversationStore(str(Path(tmp) / "conversations.db"))


def test_add_turn_and_history():
    with tempfile.TemporaryDirectory() as tmp:
        store = _store(tmp)
        cid = store.new_id()
        store.add_turn(
            cid,
            "What is RAG?",
            "RAG is ... [1]",
            sources=[{"index": 1, "chunk_id": "c1", "score": 0.9, "source": "a.csv", "preview": "p"}],
            generation_metrics={"faithfulness_proxy": 0.8},
        )
        store.add_turn(cid, "Explain more", "More details [1]")

        assert store.get_history(cid, max_turns=6) == [
            ("What is RAG?", "RAG is ... [1]"),
            ("Explain more", "More details [1]"),
        ]
        assert store.get_history(cid, max_turns=1) == [("Explain more", "More details [1]")]

        convo = store.get_conversation(cid)
        assert convo["title"] == "What is RAG?"
        assert len(convo["messages"]) == 4
        assert convo["messages"][1]["sources"][0]["source"] == "a.csv"
        assert convo["messages"][1]["generation_metrics"]["faithfulness_proxy"] == 0.8

        convs = store.list_conversations()
        assert len(convs) == 1 and convs[0]["message_count"] == 4


def test_persistence_across_instances():
    with tempfile.TemporaryDirectory() as tmp:
        path = str(Path(tmp) / "conversations.db")
        s1 = ConversationStore(path)
        cid = s1.new_id()
        s1.add_turn(cid, "Hi", "Hello!")
        s2 = ConversationStore(path)
        assert s2.get_history(cid) == [("Hi", "Hello!")]


def test_delete_conversation_and_all():
    with tempfile.TemporaryDirectory() as tmp:
        store = _store(tmp)
        a, b = store.new_id(), store.new_id()
        store.add_turn(a, "A question", "A answer")
        store.add_turn(b, "B question", "B answer")
        assert store.delete_conversation(a) is True
        assert store.get_conversation(a) is None
        assert store.delete_conversation(a) is False
        assert store.delete_all() == 1
        assert store.list_conversations() == []
        assert store.get_history(b) == []


def test_long_title_truncated():
    with tempfile.TemporaryDirectory() as tmp:
        store = _store(tmp)
        cid = store.new_id()
        store.add_turn(cid, "word " * 40, "ok")
        title = store.list_conversations()[0]["title"]
        assert len(title) <= 70 and title.endswith("...")


if __name__ == "__main__":
    import inspect

    tests = [f for name, f in list(globals().items()) if name.startswith("test_") and inspect.isfunction(f)]
    passed = 0
    for t in tests:
        t()
        passed += 1
        print(f"  PASS: {t.__name__}")
    print(f"\n{passed}/{len(tests)} tests passed.")
