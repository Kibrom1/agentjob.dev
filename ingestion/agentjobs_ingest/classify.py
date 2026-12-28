"""Rule-based relevance, category and tag classification.

Relevance needs two independent signals so generic "AI" or go-to-market roles
stay off the board:
  1. the title names a technical role (and not a sales/recruiting one). Managing,
     pre-sales, partner and developer education roles count as technical.
  2. the posting is about LLM agents or serving them: a core term in the title,
     or (for non-domain titles) one of
       - an inference-infrastructure title backed by serving-stack detail
       - at least two distinct agent-family terms in the body, plus either enough
         weighted score or agents named again and again
     See MIN_AGENT_HITS / RELEVANCE_THRESHOLD / MIN_AGENT_MENTIONS.

Changes are scored against the eval set: see ingestion/eval/README.md.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


def _terms(*patterns: str) -> list[re.Pattern[str]]:
    return [re.compile(rf"(?<![a-z0-9]){pattern}(?![a-z0-9])", re.IGNORECASE) for pattern in patterns]


ENGINEERING_TITLE = re.compile(
    r"\b(engineer(s|ing)?|developers?|architects?|scientists?|researchers?|research\s+engineer|swe|sre|"
    r"member\s+of\s+(the\s+)?technical\s+staff|mts|programmer|tech(nical)?\s+lead)\b",
    re.IGNORECASE,
)

# Pre-sales ("Sales Engineer", "Pre-Sales Architect") and partner engineering are
# technical roles and belong when the posting is about agents; selling does not.
EXCLUDED_TITLE = re.compile(
    r"\b((?<!pre-)(?<!pre\s)sales(?!\s+(engineer|architect))|account\s+(executive|manager)|recruit(er|ing)|talent|marketing|"
    r"customer\s+success|support\s+engineer|partnerships?|business\s+development|"
    r"product\s+designer|copywriter|legal|counsel|finance|accountant)\b",
    re.IGNORECASE,
)

AGENT_TERMS = _terms(
    r"agents?",
    r"agentic",
    r"multi[-\s]?agents?",
    r"langgraph",
    r"langchain",
    r"llama\s?index",
    r"autogen",
    r"crew\s?ai",
    r"semantic\s+kernel",
    r"tool[-\s](use|calling)",
    r"function[-\s]calling",
    r"mcp",
    r"model\s+context\s+protocol",
)

LLM_TERMS = _terms(
    r"llms?",
    r"large\s+language\s+models?",
    r"vllm",
    r"llama\.cpp",
    r"ollama",
    r"llm\s+inference",
)

# Either list in the title qualifies an engineering role (title path).
CORE_TERMS = AGENT_TERMS + LLM_TERMS

# Domain-specific roles that only mention agents/LLMs as company boilerplate.
# Applied to the body path only: a title with its own agent/LLM term still
# qualifies (e.g. "Agent Security Engineer").
DOMAIN_TITLE_DENY = re.compile(
    r"\b(bioinformatics|biolog\w*|chemi\w*|drug|clinical|discovery|forecast\w*|data\s+scien\w*|"
    r"security|fraud|actuar\w*|quant|hardware|mechanical|electrical|supply\s+chain|ads?|growth|"
    # Internal tooling and company-operations teams whose postings name agents
    # only as a skill, a side topic or part of the company description.
    r"certification|sap|av|people\s+products|workplace|employee\s+experience|identity|"
    r"trust\s*(?:&|and)\s*safety|site\s+reliability)\b"
    # A bare "Full-stack" title says nothing about what is being built.
    r"|,\s*full[-\s]?stack\s*$",
    re.IGNORECASE,
)

SUPPORT_TERMS = _terms(
    r"rag",
    r"retrieval[-\s]augmented",
    r"embeddings?",
    r"vector\s+(database|store|search)",
    r"prompt\s+engineering",
    r"fine[-\s]?tun(e|ing)",
    r"evals?",
    r"guardrails?",
    r"inference",
    r"generative\s+ai",
    r"genai",
    r"foundation\s+models?",
    r"openai",
    r"anthropic",
    r"claude",
    r"gpt-?\d?",
    r"transformers?",
    r"pytorch",
)

AI_TITLE = re.compile(r"\b(ai|a\.i\.|ml|machine\s+learning|applied\s+ai)\b", re.IGNORECASE)

# STRICTNESS KNOB (body path). A generic-titled role needs at least
# MIN_AGENT_HITS distinct agent-family terms in the body AND a weighted score of
# at least RELEVANCE_THRESHOLD. Raise either to be stricter, lower to relax.
MIN_AGENT_HITS = 2
RELEVANCE_THRESHOLD = 8.0

# Management and customer-facing postings describe the product and the team, not
# the frameworks, so the weighted score undercounts them. Naming agents this often
# is well past the few mentions a company description adds.
AGENT_MENTION = re.compile(r"(?<![a-z0-9])(agents?|agentic)(?![a-z0-9])", re.IGNORECASE)
MIN_AGENT_MENTIONS = 8

# Inference-serving roles rarely mention agents, but local LLM infrastructure is
# in scope. They need all three: the title, an LLM term, and serving-stack detail
# (so company boilerplate about "inference" is not enough). Selling it does not count.
INFRA_TITLE = re.compile(r"\b(inference|model\s+(serving|efficiency|performance)|ai\s+runtime)\b", re.IGNORECASE)
SALES_TITLE = re.compile(r"\bsales\b", re.IGNORECASE)

SERVING_TERMS = _terms(
    r"vllm",
    r"sglang",
    r"tensorrt(-llm)?",
    r"cuda",
    r"gpus?",
    r"quantiz(ation|ed)",
    r"kv[-\s]cach(e|ing)",
    r"model\s+serving",
    r"throughput",
    r"accelerators?",
    r"kernels?",
)

MODEL_TERMS = LLM_TERMS + _terms(r"foundation\s+models?")
MIN_SERVING_HITS = 2


@dataclass(frozen=True, slots=True)
class Relevance:
    relevant: bool
    score: float
    reason: str


def _distinct_hits(patterns: list[re.Pattern[str]], text: str) -> int:
    return sum(1 for pattern in patterns if pattern.search(text))


def assess_relevance(title: str, body: str) -> Relevance:
    if not ENGINEERING_TITLE.search(title):
        return Relevance(False, 0.0, "not an engineering title")
    if EXCLUDED_TITLE.search(title):
        return Relevance(False, 0.0, "excluded title")

    core_in_title = _distinct_hits(CORE_TERMS, title)
    if core_in_title:
        return Relevance(True, 10.0 + core_in_title, "core term in title")

    if DOMAIN_TITLE_DENY.search(title):
        return Relevance(False, 0.0, "domain title")

    if (
        INFRA_TITLE.search(title)
        and not SALES_TITLE.search(title)
        and _distinct_hits(SERVING_TERMS, body) >= MIN_SERVING_HITS
        and _distinct_hits(MODEL_TERMS, body)
    ):
        return Relevance(True, 10.0, "inference infrastructure role")

    agent_hits = _distinct_hits(AGENT_TERMS, body)
    llm_hits = _distinct_hits(LLM_TERMS, body)
    score = 3.0 * agent_hits + 1.0 * llm_hits + 0.5 * _distinct_hits(SUPPORT_TERMS, body)
    if AI_TITLE.search(title):
        score += 1.5
    if agent_hits >= MIN_AGENT_HITS and score >= RELEVANCE_THRESHOLD:
        return Relevance(True, score, "body signals")

    mentions = len(AGENT_MENTION.findall(body))
    if agent_hits >= MIN_AGENT_HITS and mentions >= MIN_AGENT_MENTIONS:
        return Relevance(True, score, "repeated agent mentions")
    if agent_hits < MIN_AGENT_HITS:
        return Relevance(False, score, "insufficient agent evidence")
    return Relevance(False, score, "insufficient agent/LLM signal")


# Ordered by priority: earlier categories win ties.
CATEGORY_RULES: list[tuple[str, list[re.Pattern[str]]]] = [
    (
        "local-llm-infra",
        _terms(r"vllm", r"llama\.cpp", r"ollama", r"tensorrt(-llm)?", r"triton", r"cuda", r"gpus?", r"quantiz(ation|ed)",
               r"model\s+serving", r"inference", r"on[-\s]device", r"kernels?"),
    ),
    (
        "evals-observability",
        _terms(r"(?:evals?|(?:llm|agent|model)\s+evaluations?|evaluation\s+(?:harness|framework|pipeline|suite)e?s?)",
               r"observability", r"guardrails?", r"red[-\s]team(ing)?", r"tracing", r"benchmarks?"),
    ),
    (
        "retrieval-memory",
        _terms(r"rag", r"retrieval", r"vector\s+(database|store|search)", r"embeddings?", r"search", r"memory",
               r"knowledge\s+graphs?", r"pgvector"),
    ),
    (
        "multi-agent-systems",
        _terms(r"multi[-\s]?agents?", r"agent\s+swarms?", r"crew\s?ai", r"autogen", r"agent[-\s]to[-\s]agent",
               r"collaborative\s+agents"),
    ),
    (
        "tool-use-backends",
        _terms(r"tool[-\s](use|calling)", r"function[-\s]calling", r"mcp", r"model\s+context\s+protocol",
               r"sandbox(es|ing)?", r"integrations?", r"browser\s+automation", r"computer\s+use"),
    ),
    (
        "agent-orchestration",
        _terms(r"langgraph", r"orchestration", r"workflows?", r"planning", r"agents?", r"agentic", r"temporal"),
    ),
    (
        "agent-platform",
        _terms(r"platform", r"sdks?", r"dev\s?tools", r"developer\s+tools", r"frameworks?", r"infrastructure",
               r"apis?"),
    ),
]

DEFAULT_CATEGORY = "agent-platform"

# Counted in a title only. In a posting's text these are mostly company
# description ("AI safety") or hiring boilerplate ("evaluation of applicants").
TITLE_ONLY_TERMS: dict[str, list[re.Pattern[str]]] = {
    "evals-observability": _terms(r"safety", r"evaluations?"),
}


# Multi-agent work is named by one phrase, while orchestration collects "agents",
# "workflows" and "planning" from almost any posting, so counting distinct terms
# never files a job under multi-agent systems. It is decided by name instead.
# Framework names are left out: postings list them as examples of experience.
MULTI_AGENT_MENTION = re.compile(
    r"(?<![a-z0-9])(multi[-\s]?agents?|multiple\s+(ai\s+)?agents|agent[-\s]swarms?|agent[-\s]to[-\s]agent|"
    r"collaborative\s+agents)(?![a-z0-9])",
    re.IGNORECASE,
)
# A title naming one of these says more about the work than "multi-agent" does.
SPECIALIST_CATEGORIES = frozenset({"local-llm-infra", "evals-observability", "retrieval-memory"})
# Categories that win on words most agent postings contain.
GENERIC_CATEGORIES = frozenset({"agent-orchestration", "agent-platform", "tool-use-backends"})
# Once or twice can be a company describing its product.
MIN_MULTI_AGENT_MENTIONS = 3


def _title_categories(title: str) -> set[str]:
    return {
        slug
        for slug, patterns in CATEGORY_RULES
        if _distinct_hits(patterns + TITLE_ONLY_TERMS.get(slug, []), title)
    }


def classify_category(title: str, body: str) -> str:
    in_title = _title_categories(title)
    # Specialist work named in the title wins: otherwise the everyday agent
    # wording of the text outvotes it.
    if specialist := in_title & SPECIALIST_CATEGORIES:
        return _scored_category(title, body, specialist)
    if MULTI_AGENT_MENTION.search(title):
        return "multi-agent-systems"

    best_slug = _scored_category(title, body)
    if (
        best_slug in GENERIC_CATEGORIES
        # "Agent" alone does not narrow the work down; any other category does.
        and in_title <= {"agent-orchestration"}
        and len(MULTI_AGENT_MENTION.findall(body)) >= MIN_MULTI_AGENT_MENTIONS
    ):
        return "multi-agent-systems"
    return best_slug


def _scored_category(title: str, body: str, only: set[str] | None = None) -> str:
    best_slug = DEFAULT_CATEGORY
    best_score = 0.0
    for slug, patterns in CATEGORY_RULES:
        if only is not None and slug not in only:
            continue
        in_title = _distinct_hits(patterns + TITLE_ONLY_TERMS.get(slug, []), title)
        score = 3.0 * in_title + _distinct_hits(patterns, body)
        if score > best_score:
            best_slug, best_score = slug, score
    return best_slug


TAG_RULES: list[tuple[str, re.Pattern[str]]] = [
    (display, pattern)
    for display, pattern in (
        ("LangGraph", r"langgraph"),
        ("LangChain", r"langchain"),
        ("LlamaIndex", r"llama\s?index"),
        ("AutoGen", r"autogen"),
        ("CrewAI", r"crew\s?ai"),
        ("MCP", r"mcp|model\s+context\s+protocol"),
        ("Multi-Agent", r"multi[-\s]?agents?"),
        ("RAG", r"rag|retrieval[-\s]augmented"),
        ("Evals", r"evals?|(llm|agent|model)\s+evaluations?|evaluation\s+(harness|framework|pipeline|suite)e?s?"),
        ("vLLM", r"vllm"),
        ("llama.cpp", r"llama\.cpp"),
        ("Ollama", r"ollama"),
        ("CUDA", r"cuda"),
        ("PyTorch", r"pytorch"),
        ("Fine-tuning", r"fine[-\s]?tun(e|ing)"),
        ("pgvector", r"pgvector"),
        ("Pinecone", r"pinecone"),
        ("Temporal", r"temporal\.io|temporal\s+workflows?"),
        ("Ray", r"ray\s+(serve|cluster|core)|anyscale"),
        ("Kubernetes", r"kubernetes|k8s"),
        ("Python", r"python"),
        ("TypeScript", r"typescript"),
        ("Go", r"golang|go\s+\(golang\)"),
        ("Rust", r"rust"),
    )
    # Grouped, so both boundaries apply to every alternative.
    for pattern in [re.compile(rf"(?<![a-z0-9])(?:{pattern})(?![a-z0-9])", re.IGNORECASE)]
]

MAX_TAGS = 12


def extract_tags(title: str, body: str) -> list[str]:
    text = f"{title}\n{body}"
    return [display for display, pattern in TAG_RULES if pattern.search(text)][:MAX_TAGS]
