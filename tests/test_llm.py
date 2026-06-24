from booktrans.llm import LLMClient


class _FakeResp:
    def __init__(self, text):
        self.choices = [type("C", (), {"message": type("M", (), {"content": text})})]


class _FakeClient:
    def __init__(self, text):
        self._text = text
        self.last = None

    @property
    def chat(self):
        outer = self

        class _Chat:
            class completions:
                @staticmethod
                def create(**kw):
                    outer.last = kw
                    return _FakeResp(outer._text)

        return _Chat


def test_complete_returns_message_content():
    c = LLMClient(model="m", api_key="test-key")
    c._client = _FakeClient("Bonjour.")
    out = c.complete([{"role": "user", "content": "Hi"}])
    assert out == "Bonjour."


def test_complete_passes_model_and_temperature():
    c = LLMClient(model="mymodel", api_key="test-key")
    fake = _FakeClient("x")
    c._client = fake
    c.complete([{"role": "user", "content": "Hi"}], temperature=0.5)
    assert fake.last["model"] == "mymodel"
    assert fake.last["temperature"] == 0.5
