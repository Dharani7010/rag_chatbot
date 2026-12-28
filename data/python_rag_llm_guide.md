# Python, LLM, and RAG Learning Guide

This guide contains practical explanations, theory, and Python examples for learning Python programming, Large Language Models (LLMs), and Retrieval-Augmented Generation (RAG).

## 1. What is Python?

Python is a high-level, general-purpose programming language. It is popular because its syntax is readable, it has a large standard library, and it has many packages for web development, data science, machine learning, automation, and artificial intelligence.

A Python program is a sequence of instructions that the Python interpreter executes. Python uses dynamic typing, which means a variable does not need a declared type before it is used.

```python
name = "RAG assistant"
version = 1
is_ready = True

print(name)
print(version)
print(is_ready)
```

In this example, `name` is a string, `version` is an integer, and `is_ready` is a Boolean value.

### Common Python data types

- `str`: text, for example `"hello"`
- `int`: whole numbers, for example `42`
- `float`: decimal numbers, for example `3.14`
- `bool`: `True` or `False`
- `list`: an ordered, mutable collection
- `tuple`: an ordered, immutable collection
- `dict`: key-value pairs
- `set`: unique unordered values

```python
user = {
    "name": "Asha",
    "age": 25,
    "skills": ["Python", "RAG"]
}

print(user["name"])
print(user["skills"][0])
```

## 2. Python control flow

Control flow determines which instructions run and how often they run.

```python
score = 82

if score >= 80:
    print("Excellent")
elif score >= 60:
    print("Pass")
else:
    print("Try again")
```

A `for` loop repeats over a sequence. A `while` loop repeats while a condition is true.

```python
questions = ["What is Python?", "What is RAG?"]

for question in questions:
    print(question)
```

List comprehensions provide a short way to create lists.

```python
numbers = [1, 2, 3, 4, 5]
squares = [number ** 2 for number in numbers]
print(squares)
```

## 3. Functions and type hints

A function groups reusable logic. Functions make programs easier to test, read, and maintain.

```python
def add_numbers(first: int, second: int) -> int:
    return first + second

result = add_numbers(5, 7)
print(result)
```

The type hints describe the expected input and output types. Python does not enforce these hints at runtime by default, but tools such as type checkers and editors can use them to detect mistakes.

A function can have a default argument:

```python
def greet(name: str, language: str = "English") -> str:
    return f"Hello {name}. Language: {language}"

print(greet("Asha"))
print(greet("Asha", "Python"))
```

## 4. Exceptions and safe error handling

An exception is an event that interrupts normal program execution. Use `try` and `except` when an operation can fail and the program should handle the failure gracefully.

```python
def divide(first: float, second: float) -> float:
    if second == 0:
        raise ValueError("The divisor cannot be zero")
    return first / second

try:
    print(divide(10, 2))
except ValueError as error:
    print(f"Input error: {error}")
```

Avoid catching every error without a reason. A broad `except Exception` can hide real programming bugs.

## 5. Files, JSON, and CSV data

Python can read and write text files using `open`. The `with` statement closes the file automatically.

```python
from pathlib import Path

path = Path("notes.txt")
path.write_text("Python is useful for RAG applications.", encoding="utf-8")
text = path.read_text(encoding="utf-8")
print(text)
```

JSON is useful for structured data exchanged between applications.

```python
import json

record = {"question": "What is RAG?", "category": "AI"}
encoded = json.dumps(record)
decoded = json.loads(encoded)
print(decoded["question"])
```

CSV is useful for tables such as FAQ datasets. A good FAQ CSV normally contains columns such as `id`, `question`, `answer`, `category`, and `keywords`.

```python
import csv

with open("faq.csv", newline="", encoding="utf-8") as file:
    reader = csv.DictReader(file)
    for row in reader:
        print(row["question"])
        print(row["answer"])
```

## 6. Object-oriented Python

A class defines the structure and behavior of an object. An object is an instance of a class.

```python
class Document:
    def __init__(self, title: str, text: str):
        self.title = title
        self.text = text

    def preview(self, limit: int = 40) -> str:
        return self.text[:limit]

article = Document("RAG", "Retrieval-Augmented Generation uses retrieved context.")
print(article.title)
print(article.preview())
```

Classes are useful when a system has related state and behavior. In a RAG system, examples include a document loader, an embedder, a vector store, and a retriever.

## 7. What is an LLM?

A Large Language Model, or LLM, is a machine-learning model trained on a very large collection of text. It learns statistical patterns between tokens and predicts likely next tokens. A token can be a word, part of a word, punctuation, or another text unit.

An LLM does not retrieve facts from a database by default. It generates text based on its learned parameters and the prompt supplied at runtime. This is why an LLM can produce fluent but incorrect information, commonly called hallucination.

### Important LLM concepts

- **Tokenization** converts text into tokens.
- **Context window** is the maximum amount of input and output the model can process at one time.
- **Temperature** controls randomness. Lower values are usually more predictable.
- **Prompt** is the instruction and input given to the model.
- **System instruction** defines the assistant's behavior and constraints.
- **Generation** is the model's produced answer.

A simple conceptual call looks like this:

```python
messages = [
    {"role": "system", "content": "Answer using only the supplied context."},
    {"role": "user", "content": "What is Python?"}
]
```

A production application should keep API keys in environment variables rather than writing them in source code.

## 8. Prompt engineering theory

Prompt engineering is the practice of writing clear instructions and useful context for a language model. A strong prompt usually defines the task, the allowed information, the desired output format, and what to do when information is missing.

A grounded RAG prompt often contains:

1. A system instruction.
2. Numbered context passages.
3. The user's question.
4. Citation instructions.
5. A rule for missing information.

Example:

```text
Answer only from the numbered passages.
Cite every factual claim immediately with [1], [2], or another passage number.
If the answer is not in the passages, say that it was not found.

[1] Python is a general-purpose programming language.

Question: What is Python?
```

The instruction to use only the context reduces hallucination, but it cannot guarantee perfect behavior. The application should still validate retrieval quality and allow users to inspect sources.

## 9. What is RAG?

Retrieval-Augmented Generation combines information retrieval with language generation. Instead of asking an LLM to answer only from its training, the system first searches an external knowledge base and puts relevant passages into the prompt.

The typical RAG flow is:

1. Ingest documents.
2. Clean the text.
3. Split documents into chunks.
4. Create embeddings for the chunks.
5. Store the chunks and embeddings.
6. Receive a user question.
7. Retrieve relevant chunks.
8. Optionally rerank the chunks.
9. Build a grounded prompt.
10. Generate an answer with citations.

A simplified Python representation is:

```python
def answer_question(question, documents, llm):
    chunks = retrieve(question, documents, top_k=5)
    context = "\n\n".join(chunk.text for chunk in chunks)
    prompt = f"Context:\n{context}\n\nQuestion: {question}"
    return llm.complete(prompt)
```

The key idea is that the LLM receives relevant external context at question time.

## 10. Document chunking

Chunking splits a long document into smaller passages before embedding. A chunk should be large enough to preserve meaning but small enough to retrieve precisely and fit in the model context window.

Overlapping chunks share a small amount of text. Overlap prevents an important sentence at a chunk boundary from losing its context.

```python
def fixed_chunks(text: str, size: int = 500, overlap: int = 50):
    step = size - overlap
    return [text[index:index + size] for index in range(0, len(text), step)]
```

Common chunking strategies include:

- **Fixed-size chunking**: simple character or token windows.
- **Sentence chunking**: keeps sentences together.
- **Recursive chunking**: tries paragraphs, sentences, and words in that order.
- **Structure-aware chunking**: respects headings, tables, or document sections.

The best chunk size depends on the document type. FAQs often work well as one chunk per question and answer. Technical manuals usually benefit from heading-aware or recursive chunking.

## 11. Embeddings and vector search

An embedding is a numerical vector representing the meaning of text. Similar texts should have vectors that are close together in vector space.

For two vectors A and B, cosine similarity is commonly defined as:

```text
cosine_similarity(A, B) = (A dot B) / (||A|| * ||B||)
```

A value near 1 means the vectors point in a similar direction. A value near 0 means they are less similar. The exact range and interpretation depend on normalization and the embedding model.

```python
from math import sqrt

def cosine_similarity(first, second):
    dot = sum(a * b for a, b in zip(first, second))
    first_norm = sqrt(sum(value * value for value in first))
    second_norm = sqrt(sum(value * value for value in second))
    if first_norm == 0 or second_norm == 0:
        return 0.0
    return dot / (first_norm * second_norm)
```

Vector databases such as ChromaDB store vectors and metadata and return the nearest records for a query vector.

## 12. Sparse, dense, and hybrid retrieval

Dense retrieval uses embeddings and captures semantic meaning. It can match different wording, such as `vehicle` and `car`.

Sparse retrieval uses exact or weighted terms. BM25 is a common sparse ranking algorithm. It is strong for product IDs, error codes, acronyms, names, and rare words.

Hybrid retrieval combines both methods:

```python
dense_score = 0.6 * dense_result.score
sparse_score = 0.4 * sparse_result.score
combined_score = dense_score + sparse_score
```

The weights should be tuned using an evaluation set. A technical knowledge base with many error codes may need a higher sparse weight. A conceptual knowledge base may benefit from a higher dense weight.

## 13. Reranking

Initial retrieval is usually fast but approximate. A reranker receives the question and each candidate passage together and produces a more precise relevance score. This is often called second-stage retrieval.

The process is:

1. Retrieve a larger candidate pool, such as 25 passages.
2. Give the question and each passage to a cross-encoder.
3. Sort candidates by the reranker score.
4. Send only the best passages to the LLM.

Reranking can improve answer quality, but it adds latency and CPU or GPU cost.

## 14. RAG theory: precision and recall

Retrieval quality can be evaluated with labeled queries. Each query has a set of relevant chunk IDs.

- **Precision@k**: how many of the top k retrieved chunks are relevant.
- **Recall@k**: how many relevant chunks were found in the top k.
- **MRR**: how high the first relevant result appears.
- **NDCG**: rewards relevant results near the top and supports graded relevance.

Example:

```python
retrieved = ["chunk-a", "chunk-x", "chunk-b"]
relevant = {"chunk-a", "chunk-b"}

precision_at_3 = 2 / 3
recall_at_3 = 2 / 2
```

High recall helps the system find the answer. High precision reduces irrelevant context and distracts the LLM less. A production system should evaluate retrieval after changing chunking, embeddings, or retrieval weights.

## 15. Hallucination and grounding

A hallucination is an answer that sounds plausible but is not supported by the source data. RAG reduces hallucination by supplying relevant passages, requiring citations, and instructing the model not to use outside knowledge.

Useful safeguards include:

- Refuse to answer when no related content is retrieved.
- Cite every factual claim.
- Display the source passages to the user.
- Use a relevance threshold or keyword relatedness check.
- Keep temperature low for factual answers.
- Log user feedback and incorrect answers.
- Test with questions whose answers are known.

No single safeguard is perfect. The safest design combines retrieval checks, prompt constraints, citations, and evaluation.

## 16. Complete mini RAG example in Python

This example demonstrates the basic shape of a RAG application without a specific vector database or LLM provider.

```python
from dataclasses import dataclass

@dataclass
class Chunk:
    text: str
    score: float = 0.0


def retrieve(question: str, chunks: list[Chunk], top_k: int = 2) -> list[Chunk]:
    question_words = set(question.lower().split())

    for chunk in chunks:
        chunk_words = set(chunk.text.lower().split())
        chunk.score = len(question_words & chunk_words)

    return sorted(chunks, key=lambda item: item.score, reverse=True)[:top_k]


def build_prompt(question: str, chunks: list[Chunk]) -> str:
    context = "\n\n".join(
        f"[{index}] {chunk.text}"
        for index, chunk in enumerate(chunks, start=1)
    )
    return (
        "Answer only from the context and cite claims with [1], [2], etc.\n\n"
        f"Context:\n{context}\n\nQuestion: {question}"
    )


knowledge = [
    Chunk("Python is a general-purpose programming language."),
    Chunk("RAG retrieves passages before asking an LLM to generate an answer."),
]

question = "What does RAG do?"
selected = retrieve(question, knowledge)
prompt = build_prompt(question, selected)
print(prompt)
```

A production version replaces the simple word-overlap retrieval with embeddings, BM25, a vector database, reranking, and a configured LLM client.

## 17. Practical project organization

A maintainable Python RAG project usually separates responsibilities:

- `ingestion/`: read files, web pages, or databases.
- `processing/`: clean, normalize, chunk, and add metadata.
- `embeddings/`: convert text to vectors.
- `vectorstore/`: persist and search vectors.
- `retrieval/`: dense, sparse, hybrid, and reranking logic.
- `generation/`: prompts, LLM clients, citations, and memory.
- `evaluation/`: retrieval and answer-quality measurement.
- `api/`: HTTP endpoints and validation.
- `tests/`: unit and integration tests.

This separation makes it possible to change the embedding model or vector database without rewriting the API or prompt logic.

## 18. Recommended learning path

1. Learn Python variables, collections, conditions, loops, and functions.
2. Practice files, JSON, CSV, exceptions, classes, and virtual environments.
3. Learn basic machine-learning ideas: vectors, similarity, training, and evaluation.
4. Learn tokens, prompts, context windows, and LLM generation.
5. Build a keyword search program.
6. Build embedding search over a small document set.
7. Add chunking, a vector database, and citations.
8. Add hybrid retrieval, reranking, feedback, and evaluation.

The most important RAG principle is simple: retrieve reliable evidence first, then ask the language model to explain only that evidence.
