# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.

"""
Fast JSON helpers backed by msgspec.

The interface is a subset of what's supported by stdlib json.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

import msgspec

if TYPE_CHECKING:
    from _typeshed import SupportsRead, SupportsWrite


def loads(s: str | bytes | bytearray) -> Any:
    try:
        return msgspec.json.decode(s)
    except msgspec.DecodeError as e:
        # Preserve stdlib semantics where decode errors are a ValueError.
        raise ValueError(str(e)) from e


def load(fh: SupportsRead[str | bytes]) -> Any:
    return loads(fh.read())


def dumps(
    obj: Any,
    default: Callable[[Any], Any] | None = None,
    indent: int | None = None,
    sort_keys: bool = False,
) -> str:
    if indent and indent != 2:
        raise ValueError("An indent other than 2 is not supported!")

    data = msgspec.json.encode(
        obj, enc_hook=default, order="sorted" if sort_keys else None
    )
    if indent:
        data = msgspec.json.format(data, indent=2)
    return data.decode("utf-8")


def dump(obj: Any, fh: SupportsWrite[str], **kwargs) -> None:
    fh.write(dumps(obj, **kwargs))
