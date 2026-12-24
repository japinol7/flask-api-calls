import nh3

# HTML elements allowed in NASA APOD explanations
ALLOWED_TAGS = frozenset({
    'p', 'br',
    'b', 'strong',
    'i', 'em',
    'u',
    'blockquote',
    'ul', 'ol', 'li',
    'a',
    'sub', 'sup',
    })

# Only these attributes are permitted on links
ALLOWED_ATTRIBUTES = {
    'a': frozenset({'href', 'title'}),
    }

# Only standard web links are permitted
ALLOWED_URL_SCHEMES = frozenset({
    'http', 'https',
    })

# Configure the sanitizer once, at module initialization
HTML_CLEANER = nh3.Cleaner(
    tags=ALLOWED_TAGS,
    clean_content_tags=frozenset({'script', 'style'}),
    attributes=ALLOWED_ATTRIBUTES,
    url_schemes=ALLOWED_URL_SCHEMES,
    url_relative='deny',
    link_rel='noopener noreferrer',
    strip_comments=True,
    )


def sanitize_html(html_string):
    """Sanitizes an HTML string while preserving safe formatting.
    - Preserves basic formatting and hyperlinks.
    - Removes unsupported HTML elements.
    - Removes scripts, styles and their contents.
    - Removes unsafe attributes and URLs.
    - Rejects relative URLs.
    - Adds security attributes to hyperlinks.

    Args:
        html_string (str): HTML content to sanitize.

    Returns:
        str: Sanitized HTML, or an empty string for invalid input.
    """
    if not isinstance(html_string, str) or not html_string:
        return ''

    return HTML_CLEANER.clean(html_string)
