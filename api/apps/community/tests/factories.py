from apps.community.models import Comment


def make_comment(
    product,
    author,
    *,
    body: str = "Tekst",
    status: str = Comment.Status.PUBLISHED,
    parent: Comment | None = None,
) -> Comment:
    """Creates a comment directly in the database (no moderation rules), with a consistent depth."""
    return Comment.objects.create(
        product=product,
        author=author,
        parent=parent,
        depth=parent.depth + 1 if parent else 1,
        body=body,
        status=status,
    )
