"""Mocked contract tests for the optional OpenAI-compatible embedder."""

from types import SimpleNamespace

import pytest

from automated_document_parser import EmbeddingBackend, OpenAICompatibleEmbedder


class FakeEmbeddingsAPI:
    def __init__(self, response_factory=None):
        self.calls = []
        self.response_factory = response_factory

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.response_factory is not None:
            return self.response_factory(kwargs)
        texts = kwargs["input"]
        # Deliberately reverse provider response order; each item retains its index.
        data = [
            SimpleNamespace(
                index=index, embedding=[float(len(text)), float(index), 1.0]
            )
            for index, text in reversed(list(enumerate(texts)))
        ]
        return SimpleNamespace(data=data)


class FakeClient:
    def __init__(self, response_factory=None):
        self.embeddings = FakeEmbeddingsAPI(response_factory)


def test_openai_compatible_embedder_batches_and_restores_input_order():
    client = FakeClient()
    embedder = OpenAICompatibleEmbedder(
        model="test-embedding-model",
        dimensions=3,
        batch_size=2,
        client=client,
    )

    assert isinstance(embedder, EmbeddingBackend)
    vectors = embedder.embed_documents(["first", "second text", "third"])

    assert vectors == [
        [5.0, 0.0, 1.0],
        [11.0, 1.0, 1.0],
        [5.0, 0.0, 1.0],
    ]
    assert len(client.embeddings.calls) == 2
    assert client.embeddings.calls[0]["model"] == "test-embedding-model"
    assert client.embeddings.calls[0]["dimensions"] == 3
    assert client.embeddings.calls[0]["input"] == ["first", "second text"]


def test_openai_compatible_embedder_query_uses_same_request_contract():
    client = FakeClient()
    embedder = OpenAICompatibleEmbedder(model="local-model", client=client)

    assert embedder.embed_query("invoice") == [7.0, 0.0, 1.0]
    assert client.embeddings.calls == [{"model": "local-model", "input": ["invoice"]}]


def test_openai_compatible_embedder_empty_batch_skips_provider_call():
    client = FakeClient()
    embedder = OpenAICompatibleEmbedder(client=client)

    assert embedder.embed_documents([]) == []
    assert client.embeddings.calls == []


@pytest.mark.parametrize(
    "texts, expected",
    [
        (["", "valid"], "non-empty strings"),
        (["valid", None], "non-empty strings"),
    ],
)
def test_openai_compatible_embedder_rejects_invalid_texts(texts, expected):
    embedder = OpenAICompatibleEmbedder(client=FakeClient())
    with pytest.raises(ValueError, match=expected):
        embedder.embed_documents(texts)


def test_openai_compatible_embedder_rejects_malformed_provider_responses():
    malformed_responses = [
        (SimpleNamespace(data=[]), ["document"], "unexpected number"),
        (
            SimpleNamespace(data=[SimpleNamespace(index=2, embedding=[1.0, 2.0])]),
            ["document"],
            "invalid vector index",
        ),
        (
            SimpleNamespace(
                data=[
                    SimpleNamespace(index=0, embedding=[1.0, 2.0]),
                    SimpleNamespace(index=0, embedding=[1.0, 2.0]),
                ]
            ),
            ["first", "second"],
            "duplicate vector index",
        ),
        (
            SimpleNamespace(
                data=[SimpleNamespace(index=0, embedding=[float("nan"), 1.0])]
            ),
            ["document"],
            "non-finite",
        ),
        (
            SimpleNamespace(data=[SimpleNamespace(index=0, embedding=[])]),
            ["document"],
            "empty or non-finite",
        ),
        (
            SimpleNamespace(
                data=[
                    SimpleNamespace(index=0, embedding=[1.0, 2.0]),
                    SimpleNamespace(index=1, embedding=[1.0, 2.0, 3.0]),
                ]
            ),
            ["first", "second"],
            "inconsistent vector dimensions",
        ),
    ]

    for response, texts, message in malformed_responses:
        client = FakeClient(lambda kwargs, result=response: result)
        embedder = OpenAICompatibleEmbedder(client=client)
        with pytest.raises(ValueError, match=message):
            embedder.embed_documents(texts)


def test_openai_compatible_embedder_rejects_dimension_changes_between_batches():
    def response(kwargs):
        dimension = 2 if kwargs["input"][0] == "first" else 3
        return SimpleNamespace(
            data=[SimpleNamespace(index=0, embedding=[1.0] * dimension)]
        )

    embedder = OpenAICompatibleEmbedder(batch_size=1, client=FakeClient(response))
    with pytest.raises(ValueError, match="between batches"):
        embedder.embed_documents(["first", "second"])


def test_openai_compatible_embedder_validates_configuration():
    client = FakeClient()
    for kwargs in (
        {"model": ""},
        {"dimensions": 0},
        {"batch_size": 0},
        {"timeout": 0},
        {"max_retries": -1},
    ):
        with pytest.raises(ValueError):
            OpenAICompatibleEmbedder(client=client, **kwargs)


def test_openai_sdk_dependency_is_optional_and_error_is_actionable(monkeypatch):
    import builtins

    original_import = builtins.__import__

    def without_openai(name, *args, **kwargs):
        if name == "openai":
            raise ImportError("simulated missing optional dependency")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_openai)
    with pytest.raises(ImportError, match=r"automated-document-parser\[openai\]"):
        OpenAICompatibleEmbedder()


def test_openai_sdk_client_configuration_without_network():
    pytest.importorskip("openai")
    embedder = OpenAICompatibleEmbedder(
        model="text-embedding-3-small",
        api_key="test-key-not-used",
        base_url="https://embedding.invalid/v1",
        timeout=12.5,
        max_retries=1,
    )
    assert str(embedder.client.base_url).rstrip("/") == "https://embedding.invalid/v1"
    assert embedder.model == "text-embedding-3-small"
