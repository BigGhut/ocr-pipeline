import re

from shared.schemas import Entity

_natasha_initialized = False
_emb = None
_segmenter = None
_morph_tagger = None
_syntax_parser = None
_ner_tagger = None


def _init_natasha():
    global _natasha_initialized, _emb, _segmenter, _morph_tagger, _syntax_parser, _ner_tagger
    if _natasha_initialized:
        return

    from natasha import (
        NewsEmbedding,
        NewsMorphoTagger,
        NewsNERTagger,
        NewsSyntaxParser,
        Segmenter,
    )

    _emb = NewsEmbedding()
    _segmenter = Segmenter()
    _morph_tagger = NewsMorphoTagger(_emb)
    _syntax_parser = NewsSyntaxParser(_emb)
    _ner_tagger = NewsNERTagger(_emb)
    _natasha_initialized = True


def clean_text(text: str) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r"([а-яА-ЯёЁ])([A-Za-z])", r"\1 \2", text)
    text = re.sub(r"([A-Za-z])([а-яА-ЯёЁ])", r"\1 \2", text)
    text = re.sub(r"[•·●○◦▪▫–—]", "-", text)
    text = re.sub(r"[«»„""]", '"', text)
    text = re.sub(r"['']", "'", text)
    text = text.strip()
    return text


def extract_entities(text: str) -> list[Entity]:
    try:
        from natasha import Doc

        _init_natasha()

        doc = Doc(text)
        doc.segment(_segmenter)
        doc.tag_morph(_morph_tagger)
        doc.parse_syntax(_syntax_parser)
        doc.tag_ner(_ner_tagger)

        return [
            Entity(type=span.type, value=span.text, confidence=0.0)
            for span in doc.spans
        ]
    except ImportError:
        return []
