"""Shared fixtures for the test suite."""

import pytest


@pytest.fixture
def sample_article():
    return {
        "url": "https://openai.com/blog/gpt-5",
        "domain": "openai.com",
        "title": "Introducing GPT-5",
        "content": "OpenAI today announced GPT-5, a significant improvement over GPT-4. " * 10,
        "word_count": 100,
        "success": True,
        "source_email": "newsletter@example.com",
        "source_subject": "AI News Daily",
    }


@pytest.fixture
def sample_email_html():
    return """
    <html><body>
      <p>Check out this <a href="https://techcrunch.com/2024/ai-news">AI article</a> today.</p>
      <p>Also see <a href="https://unsubscribe.example.com/out">unsubscribe</a></p>
      <p>And <a href="https://twitter.com/user">Twitter</a></p>
      <p>New tool: <a href="https://github.com/openai/gpt-5">GPT-5 repo</a></p>
    </body></html>
    """
