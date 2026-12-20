
def format_sources(documents):

    sources = []
    seen_sources = set()

    for document in documents:

        page = document.metadata.get("page")
        if isinstance(page, int):
            page += 1

        source = {
            "file_name": document.metadata.get(
                "file_name",
                "Unknown"
            ),
            "page": page,
            "category": document.metadata.get(
                "category"
            )
        }

        # Avoid duplicate source entries
        source.update({"source_type": "internal", "title": document.metadata.get("title")})
        source_key = (
            source["file_name"],
            source["page"],
            source["category"]
        )

        if source_key not in seen_sources:
            sources.append(source)
            seen_sources.add(source_key)

    return sources


def format_response(answer, documents):

    return {
        "answer": answer,
        "sources": format_sources(documents)
    }


def format_hybrid_sources(internal_documents, external_sources):
    sources = format_sources(internal_documents)
    for item in external_sources:
        source = {"file_name": item.get("title", "Official government source"), "title": item.get("title"),
                  "url": item.get("url"), "page": None, "category": None, "source_type": "external",
                  "retrieved_at": item.get("retrieved_at")}
        if source["url"]:
            sources.append(source)
    return sources
