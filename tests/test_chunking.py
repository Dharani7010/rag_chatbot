import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.processing.chunking import FixedSizeChunker, RecursiveChunker, SentenceChunker, get_chunker


SAMPLE_TEXT = (
    "Retrieval-Augmented Generation combines search with language models. "
    "It first retrieves relevant passages from a knowledge base. "
    "Then it feeds those passages to an LLM as context.\n\n"
    "This grounds the model's answers in real data. "
    "It also allows citing sources. "
    "Without retrieval, the model can only rely on what it memorized during training."
)


def test_fixed_size_chunker_respects_size_and_overlap():
    chunker = FixedSizeChunker(chunk_size=50, chunk_overlap=10, min_chunk_chars=1)
    chunks = chunker.chunk(SAMPLE_TEXT)
    assert len(chunks) > 1
    assert all(len(c.text) <= 50 for c in chunks)


def test_sentence_chunker_keeps_sentences_intact():
    chunker = SentenceChunker(chunk_size=120, chunk_overlap=20, min_chunk_chars=1)
    chunks = chunker.chunk(SAMPLE_TEXT)
    assert len(chunks) >= 1
    for c in chunks:
        # every chunk should end on a sentence boundary (or be the whole text)
        assert c.text.strip()[-1] in ".!?" or c.text == SAMPLE_TEXT.strip()


def test_recursive_chunker_produces_reasonable_chunks():
    chunker = RecursiveChunker(chunk_size=100, chunk_overlap=20, min_chunk_chars=1)
    chunks = chunker.chunk(SAMPLE_TEXT)
    assert len(chunks) >= 1
    for c in chunks:
        assert len(c.text) <= 250  # generous bound; recursive splitting can slightly exceed target


def test_get_chunker_factory():
    for strategy in ["fixed", "recursive", "sentence"]:
        chunker = get_chunker(strategy, chunk_size=200, chunk_overlap=40)
        chunks = chunker.chunk(SAMPLE_TEXT)
        assert len(chunks) > 0


def test_get_chunker_rejects_unknown_strategy():
    try:
        get_chunker("nonexistent", chunk_size=200, chunk_overlap=40)
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_overlap_must_be_smaller_than_chunk_size():
    try:
        FixedSizeChunker(chunk_size=50, chunk_overlap=50)
        assert False, "expected ValueError"
    except ValueError:
        pass


if __name__ == "__main__":
    import inspect

    tests = [f for name, f in list(globals().items()) if name.startswith("test_") and inspect.isfunction(f)]
    passed = 0
    for t in tests:
        t()
        passed += 1
        print(f"  PASS: {t.__name__}")
    print(f"\n{passed}/{len(tests)} tests passed.")
