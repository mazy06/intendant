from intendant.connaissances.domain.search import MAX_CHARS, passages


def test_chunks_are_bounded_and_keep_offsets_in_the_original() -> None:
    text = ("Début du guide. " * 130) + "<!-- instruction cachée -->\n\nFin visible."
    parts = passages(text)
    assert len(parts) > 2
    assert all(text[part.start : part.end] == part.text for part in parts)
    assert all(0 < len(part.text) <= MAX_CHARS for part in parts)
    assert all("instruction cachée" not in part.text for part in parts)
    assert parts[-1].text == "Fin visible."
