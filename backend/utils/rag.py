# Later you can extend with embeddings for scheme search
def simple_rag(query, schemes):
    for scheme in schemes:
        if scheme["keyword"] in query:
            return scheme["summary"]
    return "इस योजना की जानकारी नहीं मिली।"
