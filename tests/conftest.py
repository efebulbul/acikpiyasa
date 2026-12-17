import json
from pathlib import Path

import pytest

from acikpiyasa import SourceError

FIXTURES = Path(__file__).parent / "fixtures"


class FakeHttp:
    """URL parçası → yanıt. Gerçek ağa çıkmaz; sayı verilirse o HTTP koduyla hata atar."""

    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def _find(self, url, body=None):
        self.calls.append((url, body))
        for part, response in self.routes.items():
            if part in url:
                if isinstance(response, int):
                    raise SourceError(url, url=url, status=response)
                return response
        raise SourceError(url, url=url, status=404)

    def get(self, url, **kw):
        return self._find(url)

    def post_json(self, url, body, **kw):
        res = self._find(url, body)
        return json.loads(res) if isinstance(res, (bytes, str)) else res


@pytest.fixture
def fixture():
    return lambda name: (FIXTURES / name).read_bytes()
