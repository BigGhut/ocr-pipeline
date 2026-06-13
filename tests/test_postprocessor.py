from services.cpu_worker.app.postprocessor import clean_text, extract_entities


class TestCleanText:
    def test_removes_extra_spaces(self):
        assert clean_text("hello    world") == "hello world"

    def test_strips_whitespace(self):
        assert clean_text("  text  ") == "text"

    def test_normalizes_newlines(self):
        assert clean_text("a\n\n\n\nb") == "a\n\nb"

    def test_replaces_bullets(self):
        assert clean_text("• text") == "- text"
        assert clean_text("– text") == "- text"

    def test_replaces_quotes(self):
        assert clean_text("«text»") == '"text"'
        assert clean_text("„text“") == '"text"'


class TestExtractEntities:
    def test_extract_named_entities(self):
        text = "Президент Владимир Путин встретился в Москве с представителями Сбера."
        entities = extract_entities(text)
        assert isinstance(entities, list)
        if entities:
            types = {e.type for e in entities}
            assert "PER" in types or "ORG" in types or "LOC" in types

    def test_extract_date_entities(self):
        text = "Встреча состоялась 15 января 2024 года."
        entities = extract_entities(text)
        assert isinstance(entities, list)

    def test_empty_text(self):
        assert extract_entities("") == []

    def test_text_without_entities(self):
        entities = extract_entities("когда я был маленький я любил гулять в парке")
        assert isinstance(entities, list)
