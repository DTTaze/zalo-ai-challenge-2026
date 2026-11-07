"""Unit tests for Groq multi-key rotation and duration parsing."""

from __future__ import annotations

import pytest

from src.app.config import parse_api_keys
from src.providers.groq_pool import GroqKeyPool, parse_groq_duration


def test_parse_api_keys_deduplicates_and_strips():
    raw = ' "key_a" , key_b,key_a ; key_c\n '
    assert parse_api_keys(raw) == ["key_a", "key_b", "key_c"]


def test_parse_groq_duration_formats():
    assert abs(parse_groq_duration("1m26.4s") - 86.4) < 1e-6
    assert abs(parse_groq_duration("34.9275s") - 34.9275) < 1e-6
    assert abs(parse_groq_duration("500ms") - 0.5) < 1e-6
    assert abs(parse_groq_duration("12") - 12.0) < 1e-6


@pytest.mark.asyncio
async def test_key_pool_round_robin_acquisition():
    pool = GroqKeyPool(["gsk_111111111111", "gsk_222222222222", "gsk_333333333333"])
    k0 = await pool._acquire_key(1000)
    k0.in_flight = 0
    k1 = await pool._acquire_key(1000)
    k1.in_flight = 0
    k2 = await pool._acquire_key(1000)
    k2.in_flight = 0
    assert [k0.index, k1.index, k2.index] == [0, 1, 2]
    await pool.close()

