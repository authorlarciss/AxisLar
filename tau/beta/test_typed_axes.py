"""Типы значений date/text: правила операторов (ADR-0044)."""

from __future__ import annotations

from nu.psi import Core, build_core
from nu.psi.contracts.alpha import (
    AxisDefinition,
    AxisKind,
    DateValue,
    Entity,
    EntityId,
    ErrorCode,
    Filter,
    Operator,
    Query,
    TextValue,
)


async def core_with_typed_schema() -> Core:
    core = build_core()
    await core.add_axis(AxisDefinition(name="created", kind=AxisKind.DATE))
    await core.add_axis(AxisDefinition(name="name", kind=AxisKind.TEXT, sortable=True))
    await core.add_axis(AxisDefinition(name="tags", kind=AxisKind.CATEGORICAL, multi=True))
    return core


async def test_date_range_filters() -> None:
    core = await core_with_typed_schema()
    await core.upsert(
        Entity(
            id=EntityId("e1"),
            kind="note",
            facets={"created": (DateValue(value=1735689600.0),)},
        )
    )
    query = Query(all=(Filter(axis="created", op=Operator.GT, values=(1735689500.0,)),))
    assert (await core.query(query)).ids == ("e1",)
    query = Query(all=(Filter(axis="created", op=Operator.LT, values=(1735689500.0,)),))
    assert (await core.query(query)).ids == ()


async def test_text_contains_and_equality() -> None:
    core = await core_with_typed_schema()
    await core.upsert(
        Entity(id=EntityId("e1"), kind="note", facets={"name": (TextValue(value="Berserk"),)})
    )
    contains = Query(all=(Filter(axis="name", op=Operator.CONTAINS, values=("Berserk",)),))
    assert (await core.query(contains)).ids == ("e1",)
    equal = Query(all=(Filter(axis="name", op=Operator.ANY_OF, values=("Berserk",)),))
    assert (await core.query(equal)).ids == ("e1",)


async def test_numeric_operator_on_text_is_rejected() -> None:
    import pytest

    from nu.delta.public.errors import StorageQueryError

    core = await core_with_typed_schema()
    with pytest.raises(StorageQueryError) as caught:
        await core.query(Query(all=(Filter(axis="name", op=Operator.GT, values=(1.0,)),)))
    codes = {error.code for error in caught.value.errors}
    assert ErrorCode.TYPE_MISMATCH in codes


async def test_text_contains_is_substring() -> None:
    core = await core_with_typed_schema()
    await core.upsert(
        Entity(id=EntityId("e1"), kind="note", facets={"name": (TextValue(value="Berserk edit"),)})
    )
    partial = Query(all=(Filter(axis="name", op=Operator.CONTAINS, values=("Berserk",)),))
    assert (await core.query(partial)).ids == ("e1",), "вхождение подстроки, а не равенство"
    missing = Query(all=(Filter(axis="name", op=Operator.CONTAINS, values=("Eva",)),))
    assert (await core.query(missing)).ids == ()
