"""Unit tests for app/link_extractor.py — pure URL utility functions."""

import pytest

from app.link_extractor import (
    _get_domain,
    _should_skip,
    _strip_tracking_params,
)


class TestStripTrackingParams:
    def test_removes_utm_params(self):
        url = "https://example.com/article?utm_source=newsletter&utm_medium=email"
        result = _strip_tracking_params(url)
        assert "utm_source" not in result
        assert "utm_medium" not in result
        assert "example.com/article" in result

    def test_preserves_non_tracking_params(self):
        url = "https://example.com/search?q=ai+news&page=2"
        result = _strip_tracking_params(url)
        assert "q=ai+news" in result or "q=ai" in result
        assert "page=2" in result

    def test_removes_fbclid_and_gclid(self):
        url = "https://example.com/?fbclid=abc123&gclid=xyz456&article=true"
        result = _strip_tracking_params(url)
        assert "fbclid" not in result
        assert "gclid" not in result
        assert "article=true" in result

    def test_no_query_string_unchanged(self):
        url = "https://example.com/article/intro-to-gpt5"
        assert _strip_tracking_params(url) == url

    def test_removes_ref_param(self):
        url = "https://example.com/post?ref=tldrnewsletter"
        result = _strip_tracking_params(url)
        assert "ref=" not in result

    def test_mixed_params(self):
        url = "https://example.com/post?utm_campaign=daily&id=42&mc_cid=abc"
        result = _strip_tracking_params(url)
        assert "utm_campaign" not in result
        assert "mc_cid" not in result
        assert "id=42" in result


class TestGetDomain:
    @pytest.mark.parametrize("url,expected", [
        ("https://www.techcrunch.com/article", "techcrunch.com"),
        ("https://openai.com/blog/post", "openai.com"),
        ("http://blog.example.com/post", "blog.example.com"),
        ("https://github.com/user/repo", "github.com"),
        ("not-a-url", ""),
    ])
    def test_extracts_domain(self, url, expected):
        assert _get_domain(url) == expected

    def test_strips_www(self):
        assert _get_domain("https://www.nytimes.com/") == "nytimes.com"


class TestShouldSkip:
    @pytest.mark.parametrize("url", [
        "https://example.com/unsubscribe",
        "https://twitter.com/user",
        "https://x.com/user",
        "https://facebook.com/page",
        "https://linkedin.com/company/openai",
        "https://instagram.com/openai",
        "https://example.com/image.png",
        "https://example.com/icon.jpg?size=32",
        "mailto:user@example.com",
        "https://mailchimp.com/campaigns",
        "https://list-manage.com/track",
        "https://substack.com/subscribe",
        "https://beehiiv.com/subscribe",
    ])
    def test_skips_irrelevant_urls(self, url):
        assert _should_skip(url) is True

    @pytest.mark.parametrize("url", [
        "https://techcrunch.com/2024/01/ai-news",
        "https://openai.com/blog/gpt-5",
        "https://arxiv.org/abs/2401.00001",
        "https://github.com/openai/whisper",
        "https://huggingface.co/models",
        "https://medium.com/article/ai-tools",
    ])
    def test_keeps_article_urls(self, url):
        assert _should_skip(url) is False
