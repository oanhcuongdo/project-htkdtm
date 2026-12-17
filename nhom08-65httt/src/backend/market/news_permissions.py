import hashlib
import json


def excerpt_permission_digest(source_code, url, raw_sha256, excerpt):
    """Bind a display grant to the article identity, source revision and exact excerpt."""
    fields = json.dumps(
        [source_code, url, raw_sha256, excerpt], ensure_ascii=False, separators=(",", ":"),
    )
    return hashlib.sha256(fields.encode("utf-8")).hexdigest()


def permitted_excerpt(article):
    """Legacy rows and changed or revoked grants have no display permission."""
    if (
        not article.content_excerpt
        or not article.excerpt_permission_ref.strip()
        or article.excerpt_permission_revoked
    ):
        return ""
    expected = excerpt_permission_digest(
        article.source.code, article.original_url, article.content_hash, article.content_excerpt,
    )
    return article.content_excerpt if article.excerpt_permission_digest == expected else ""
