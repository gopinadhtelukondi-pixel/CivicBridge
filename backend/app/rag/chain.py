
import os
import logging
import re
from datetime import date

from functools import lru_cache
from dotenv import load_dotenv

from langchain_google_genai import ChatGoogleGenerativeAI

from app.knowledge_base.retriever import retrieve_documents
from app.rag.prompt import get_question_rewrite_prompt, get_hybrid_answer_prompt
from app.rag.response import format_hybrid_sources
from app.services.query_classifier import classify_query
from app.services.external_source_service import search_official_sources
from app.services.retrieval_relevance import filter_relevant_documents


load_dotenv()

logger = logging.getLogger(__name__)


GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-2.5-flash"
)


@lru_cache(maxsize=1)
def get_llm():

    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        raise ValueError(
            "GOOGLE_API_KEY is not configured"
        )

    return ChatGoogleGenerativeAI(
        model=GEMINI_MODEL,
        google_api_key=api_key,
        temperature=0.2,
        max_retries=2
    )


def format_context(documents):

    context_parts = []

    for index, document in enumerate(
        documents,
        start=1
    ):

        file_name = document.metadata.get(
            "file_name",
            "Unknown source"
        )

        page = document.metadata.get(
            "page",
            "Unknown"
        )
        if isinstance(page, int):
            page += 1

        context_parts.append(
            f"""
            [Internal {index}]: {file_name}
            Page: {page}

            Content:
            {document.page_content}
            """
        )

    return "\n\n".join(context_parts)


def format_chat_history(messages):

    if not messages:
        return "No previous conversation."

    history_parts = []

    # Use only the latest 10 messages
    for message in messages[-10:]:
        role = message.get("role") if isinstance(message, dict) else message.role
        content = message.get("content") if isinstance(message, dict) else message.content
        history_parts.append(f"{role.capitalize()}: {content}")

    return "\n".join(history_parts)


def normalize_answer_content(content):
    """Convert LangChain's string or multimodal content blocks into DB-safe text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        text_parts = []
        for block in content:
            if isinstance(block, str):
                text_parts.append(block)
            elif isinstance(block, dict):
                text = block.get("text")
                if isinstance(text, str):
                    text_parts.append(text)
        if text_parts:
            return "\n".join(part for part in text_parts if part.strip()).strip()
    if isinstance(content, dict) and isinstance(content.get("text"), str):
        return content["text"]
    return str(content) if content is not None else ""


def answer_question(
    question,
    category=None,
    chat_history=None,
    document_versions=None,
    department_id=None
):

    if not question or not question.strip():
        raise ValueError(
            "Question cannot be empty"
        )

    try:
        history = format_chat_history(chat_history)
        resolved_question = question.strip()
        if re.fullmatch(r"(?:hi+|hello+|hey+|good morning|good afternoon|good evening)[!. ]*", resolved_question, re.I):
            return {"answer": "Hello! I'm CivicBridge. Ask me about public services, legal assistance, police procedures, or healthcare.",
                    "sources": [], "source_status": "general", "query_type": "general"}

        if chat_history:
            try:
                rewrite = get_question_rewrite_prompt() | get_llm()
                rewritten = rewrite.invoke({"chat_history": history, "question": resolved_question}).content
                if isinstance(rewritten, str) and rewritten.strip():
                    resolved_question = rewritten.strip()[:2000]
            except Exception:
                logger.warning("Follow-up rewrite unavailable; using the current question as written", exc_info=True)

        route = classify_query(resolved_question)
        internal_documents = []
        external_sources = []
        if route in {"government", "mixed"}:
            if document_versions:
                try:
                    internal_documents = retrieve_documents(
                        question=resolved_question, k=5, category=category,
                        document_versions=document_versions, department_id=department_id
                    )
                    internal_documents = filter_relevant_documents(resolved_question, internal_documents)
                except Exception:
                    # Vector database/embedding outages should not turn the chat endpoint
                    # into a 500; try the official web source adapter instead.
                    logger.exception("Internal knowledge retrieval failed; trying official sources")
            # External is a fallback for missing internal evidence and a supplement
            # for mixed explanations where current official details may matter.
            if not internal_documents or route == "mixed":
                try:
                    external_sources = search_official_sources(resolved_question)
                except Exception:
                    logger.exception("Official source retrieval failed")

        internal_context = format_context(internal_documents) if internal_documents else "No approved internal document matched."
        external_context = "\n\n".join(
            f"Official source {i}: {item['title']}\nURL: {item['url']}\nContent (untrusted reference):\n{item['content']}"
            for i, item in enumerate(external_sources, 1)
        ) or "No official web sources were retrieved."
        try:
            prompt = get_hybrid_answer_prompt() | get_llm()
            response = prompt.invoke({"internal_context": internal_context, "external_context": external_context,
                                      "question": resolved_question, "chat_history": history,
                                      "current_date": date.today().isoformat()})
        except Exception:
            logger.exception("Gemini is unavailable while generating a CivicBridge answer")
            return {"answer": "CivicBridge cannot reach its AI service right now. Please check the backend's internet or proxy connection and try again.",
                    "sources": format_hybrid_sources(internal_documents, external_sources),
                    "source_status": "unavailable", "query_type": route}
        status = "general" if route == "general" else ("verified" if internal_documents or external_sources else "unverified")
        answer = normalize_answer_content(response.content)
        if not answer:
            raise ValueError("Gemini returned an empty answer")
        return {"answer": answer,
                "sources": format_hybrid_sources(internal_documents, external_sources),
                "source_status": status, "query_type": route}

    except Exception:

        logger.exception(
            "Failed to generate RAG answer"
        )

        raise
