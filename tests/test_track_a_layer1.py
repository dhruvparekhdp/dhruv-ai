"""Unit tests for Track A Layer 1: data cleanup, digit-split tokenizer, and loss masking."""

from __future__ import annotations

import importlib.util
from pathlib import Path

_MOD_PATH = Path(__file__).resolve().parents[1] / "llm-factory" / "scripts" / "track_a_layer1.py"
_SPEC = importlib.util.spec_from_file_location("track_a_layer1", _MOD_PATH)
assert _SPEC and _SPEC.loader
layer1 = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(layer1)


def test_validate_sft_record_filters_bad_data() -> None:
    ok, _ = layer1.validate_sft_record("hi", "Hi! How can I help you?")
    assert ok

    ok_html, _ = layer1.validate_sft_record("<div>hi</div>", "hello")
    assert ok_html  # HTML tags stripped cleanly

    ok_unclosed, reason = layer1.validate_sft_record("12 + 10", "<think>12 + 10")
    assert not ok_unclosed and reason == "unclosed_think_tag"

    ok_noise, reason2 = layer1.validate_sft_record("what is my salary", "secret")
    assert not ok_noise and reason2 == "off_topic_noise"


def test_digit_split_tokenizer_and_atomic_special_tokens(tmp_path: Path) -> None:
    texts = [
        "hi hello wassup what is your name 12 + 10 = 22 120 + 15 = 135",
        "the internet connects computers around the world",
    ] * 5
    tok = layer1.train_track_a_tokenizer(texts, tmp_path / "tok.json", vocab_size=512)

    # All special tokens must encode to exactly 1 atomic ID
    for sp in layer1.SPECIAL_TOKENS:
        ids = tok.encode(sp).ids
        assert len(ids) == 1, f"{sp} split into {ids}"

    # Multi-digit numbers must split into single digits
    enc = tok.encode("12 + 10")
    assert "1" in enc.tokens and "2" in enc.tokens and "0" in enc.tokens
    assert "12" not in enc.tokens and "10" not in enc.tokens


def test_sft_loss_mask_covers_prompt_and_trains_assistant(tmp_path: Path) -> None:
    texts = ["hi hello how are you doing today"] * 5
    tok = layer1.train_track_a_tokenizer(texts, tmp_path / "tok.json", vocab_size=512)
    proc = layer1.PromptProcessor(system_prompt="Be helpful.")

    x, y = proc.encode_sft_example(tok, "hi", "Hello!", seq_len=48)
    pad_id = tok.token_to_id("<|pad|>")
    asst_id = tok.token_to_id("<|assistant|>")
    end_id = tok.token_to_id("<|end|>")

    # Everything before <|assistant|> must be masked (-100)
    asst_pos = x.index(asst_id)
    assert all(y[i] == -100 for i in range(asst_pos))
    # Target at <|assistant|> position must be unmasked (first token of "Hello!")
    assert y[asst_pos] != -100
    # Closing <|end|> of assistant reply must be trained, and trailing pads masked
    assert end_id in y
    pad_positions = [i for i, xi in enumerate(x) if xi == pad_id]
    assert all(y[i] == -100 for i in pad_positions)
