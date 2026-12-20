"""Small, deterministic router for CivicBridge questions."""
import re

GOVERNMENT_TERMS = re.compile(
    r"\b(eligib(?:le|ility)|apply|application|scheme|benefit|pension|subsidy|"
    r"deadline|fee|documents required|official|government|department|status|"
    r"current|latest|today|law|policy|rule|procedure|certificate|"
    r"ration|aadhaar|aadhar|apaar|academic bank of credits|voter id|license|passport|pension|complaint|helpline|"
    r"documents? (?:do i need|needed|required)|how do i apply|where can i apply|"
    r"birth certificate|income certificate|caste certificate|driving license)\b", re.I
)
EXPLANATION_TERMS = re.compile(r"\b(explain|difference|compare|what is|meaning|how does)\b", re.I)
SPORTS_TERMS = re.compile(
    r"\b(fifa|world ?cup|football|soccer|cricket|ipl|nba|basketball|tennis|"
    r"olympics?|match|score|goal|team|player|championship|grand slam)\b", re.I
)
CIVIC_INTENT_TERMS = re.compile(
    r"\b(government|official|scheme|eligib(?:le|ility)|apply|application|"
    r"benefit|subsidy|department|public service|grant|policy|law|license|passport)\b", re.I
)


def classify_query(question: str) -> str:
    """Return general, government, or mixed; default civic-category queries to government."""
    q = question.strip()
    # Do not let a selected civic category or a year push sports questions into
    # government document retrieval.
    if SPORTS_TERMS.search(q) and not CIVIC_INTENT_TERMS.search(q):
        return "general"
    has_government = bool(GOVERNMENT_TERMS.search(q))
    if has_government and EXPLANATION_TERMS.search(q):
        return "mixed"
    return "government" if has_government else "general"
