PUBLIC_METADATA = (
    "certification_related",
    "project_based", "channel", "collected_at", "publisher", "instructor",
    "organization", "thumbnail_url", "duration", "view_count", "published_date", "language",
    "currency", "price", "rating", "certification_available", "source_provider",
)


def represent_resource(resource, snapshot, skills, rank):
    return {
        "id": str(resource.pk), "type": resource.kind, "platform": resource.platform,
        "external_id": resource.external_id, "url": resource.url,
        "first_collected_at": resource.first_collected_at, "last_collected_at": resource.last_collected_at,
        **{field: snapshot.metadata.get(field) for field in PUBLIC_METADATA},
        "title": snapshot.title, "description": snapshot.description, "format": snapshot.content_format,
        "difficulty": snapshot.difficulty, "pricing": snapshot.pricing, "availability": snapshot.availability,
        "original_url": snapshot.original_url or None, "search_query": snapshot.search_query or None,
        "search_position": snapshot.search_position, "matched_skills": skills, "rank": rank,
    }
