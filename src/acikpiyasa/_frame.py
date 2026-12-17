from __future__ import annotations

from dataclasses import asdict, is_dataclass
from typing import Any, Iterable, Mapping, Union


def to_frame(items: Union[Iterable[Any], Mapping[str, Any]]) -> Any:
    """Kütüphanenin döndürdüğü listeyi (ya da sözlüğü) pandas DataFrame'e çevirir.

    pandas isteğe bağlıdır: pip install "acikpiyasa[pandas]"
    """
    try:
        import pandas as pd
    except ImportError as e:
        raise ImportError('to_frame için pandas gerekli: pip install "acikpiyasa[pandas]"') from e
    rows = items.values() if isinstance(items, Mapping) else items
    return pd.DataFrame([asdict(r) if is_dataclass(r) else r for r in rows])
