import pytest

from agentjobs_ingest.classify import assess_relevance, classify_category, extract_tags


@pytest.mark.parametrize(
    "title",
    [
        "Senior Software Engineer, Agents",
        "Staff Engineer - Multi-Agent Systems",
        "LLM Inference Engineer",
        "Member of Technical Staff, Tool Use",
        "Founding Engineer (MCP)",
    ],
)
def test_core_term_in_engineering_title_is_relevant(title):
    assert assess_relevance(title, "").relevant


@pytest.mark.parametrize(
    "title",
    [
        "Account Executive, AI Agents",
        "Technical Recruiter, LLM",
        "Product Marketing Manager, Agents",
        "Head of Partnerships",
        "Support Engineer, Agents",
    ],
)
def test_non_engineering_or_excluded_titles_are_rejected(title):
    assert not assess_relevance(title, "LLM agents with LangGraph and MCP").relevant


def test_company_boilerplate_alone_does_not_qualify():
    body = "Anthropic builds large language models like Claude. You will own billing and invoicing."
    result = assess_relevance("Software Engineer, Payments", body)
    assert not result.relevant
    assert result.score < 8


def test_body_signals_qualify_an_ai_titled_role():
    body = "Ship LLM features, build agents with tool calling, RAG pipelines, evals and fine-tuning workflows."
    assert assess_relevance("Applied AI Engineer", body).relevant


def test_single_agent_mention_does_not_qualify_an_ai_titled_role():
    body = "Ship LLM features, build agents, RAG pipelines, evals and fine-tuning workflows."
    result = assess_relevance("Applied AI Engineer", body)
    assert not result.relevant
    assert result.reason == "insufficient agent evidence"


def test_body_signals_qualify_generic_title_with_strong_evidence():
    body = "Build agentic workflows with LangGraph, tool calling and LLM routing."
    assert assess_relevance("Senior Backend Engineer", body).relevant


def test_word_boundaries_prevent_false_matches():
    # "reagents", "fragment", "trust" must not trip agent / rag / rust
    body = "Lab reagents inventory; fragment caching; trust and safety tooling."
    assert not assess_relevance("Software Engineer", body).relevant
    assert "Rust" not in extract_tags("Software Engineer", body)
    assert "RAG" not in extract_tags("Software Engineer", body)


@pytest.mark.parametrize(
    ("title", "body", "expected"),
    [
        ("Inference Engineer", "vLLM, CUDA kernels, quantization", "local-llm-infra"),
        ("Research Engineer, Evals", "build evaluation harnesses and guardrails", "evals-observability"),
        ("Engineer, Retrieval", "RAG, embeddings and vector search", "retrieval-memory"),
        ("Engineer, Multi-Agent Systems", "agents collaborate via CrewAI and AutoGen", "multi-agent-systems"),
        ("Engineer, Tool Use", "MCP servers, sandboxes and function calling", "tool-use-backends"),
        ("Senior Engineer, Agents", "LangGraph orchestration and planning", "agent-orchestration"),
        ("Platform Engineer, Agents SDK", "developer tools and SDKs", "agent-platform"),
        ("LLM Engineer", "", "agent-platform"),
    ],
)
def test_category_rules(title, body, expected):
    assert classify_category(title, body) == expected


def test_title_outweighs_body_for_category():
    body = "We also use RAG and embeddings in places."
    assert classify_category("Inference Engineer", body) == "local-llm-infra"


def test_tags_are_curated_ordered_and_capped():
    text = (
        "LangGraph LangChain LlamaIndex AutoGen CrewAI MCP multi-agent RAG evals vLLM llama.cpp Ollama "
        "CUDA PyTorch fine-tuning pgvector Pinecone Kubernetes Python TypeScript golang Rust"
    )
    tags = extract_tags("Engineer", text)
    assert len(tags) == 12
    assert tags[:3] == ["LangGraph", "LangChain", "LlamaIndex"]
    assert len(set(tag.lower() for tag in tags)) == len(tags)


BOILER = "Anthropic builds large language models like Claude and AI agents. Experience with LLM, evals, inference, openai."
REAL = "Build agentic workflows: agents with tool use, MCP servers, LLM routing and evals."


@pytest.mark.parametrize(
    ("title", "boiler_ok", "real_ok"),
    [
        ("Application Security Engineer", False, False),
        ("Senior Engineer, Bioinformatics", False, False),
        ("Research Scientist, Discovery Engineering", False, False),
        ("ML Data Scientist, Consumer Forecasting", False, False),
        ("Partner Applied AI Engineer, Oracle ISV", False, True),
        ("Software Engineer, Agents", True, True),
        ("Applied AI Engineer", False, True),
        ("Senior Backend Engineer", False, True),
        ("Research Engineer, Inference", False, True),
    ],
)
def test_wp5_before_after_table(title, boiler_ok, real_ok):
    assert assess_relevance(title, BOILER).relevant is boiler_ok
    assert assess_relevance(title, REAL).relevant is real_ok


def test_domain_deny_reasons():
    assert assess_relevance("Application Security Engineer", REAL).reason == "domain title"


def test_domain_deny_does_not_apply_when_title_has_agent_term():
    assert assess_relevance("Agent Security Engineer", "").relevant
    assert assess_relevance("LLM Security Engineer", "").relevant


def test_domain_deny_uses_word_boundaries():
    # "heads"/"loads"/"adapters" must not trip the `ads?` deny term
    assert assess_relevance("Backend Engineer, Adapters", REAL).relevant


@pytest.mark.parametrize(
    "title",
    [
        "Partner Engineer, Agents",
        "Applied AI Architects, Partner",
        "Sales Engineer, AI Platform",
        "Pre-Sales Solutions Architect",
        "Developer Education Lead",
        "Engineering Manager, Platform",
    ],
)
def test_management_and_customer_facing_roles_belong_when_about_agents(title):
    assert assess_relevance(title, REAL).relevant


@pytest.mark.parametrize(
    "title",
    [
        "Partner Engineer, Data Platform",
        "Sales Engineer, AI Platform",
        "AI Solutions Architect",
        "Developer Education Lead",
        "Engineering Manager, Platform",
    ],
)
def test_the_same_roles_stay_off_on_company_boilerplate(title):
    assert not assess_relevance(title, BOILER).relevant


@pytest.mark.parametrize(
    "title",
    [
        "Account Executive, AI Engineering",
        "Enterprise Sales Lead, Engineering Accounts",
        "Head of Partnerships, Developer Platform",
        "Senior Support Engineer",
        "Customer Success Engineer",
        "Partner Marketing Manager, Developer Tools",
    ],
)
def test_ordinary_sales_and_support_roles_stay_off(title):
    assert assess_relevance(title, REAL).reason == "excluded title"


def test_repeated_agent_mentions_qualify_a_posting_without_framework_names():
    line = "Lead the team whose agents act for customers. "
    assert assess_relevance("Engineering Manager, Oversight", "An agentic product. " + line * 7).reason == "repeated agent mentions"
    assert not assess_relevance("Engineering Manager, Oversight", "An agentic product. " + line * 6).relevant
    # One term however often is not enough: "agents" can also be people.
    assert not assess_relevance("Engineering Manager, Call Centre", line * 20).relevant


def test_general_ai_architects_stay_off_without_enough_agent_evidence():
    body = "Guide customers adopting agentic products and LLM models. Knows agentic applications."
    assert not assess_relevance("Applied AI Architect", body).relevant
    assert assess_relevance("Applied AI Architect", REAL).relevant


@pytest.mark.parametrize(
    "title",
    ["Software Engineer, LLM Platform", "AI Engineer, MCP", "Staff Engineer, Agentic Systems", "Research Engineer, LLM Inference"],
)
def test_regression_core_title_terms_still_pass_with_empty_body(title):
    assert assess_relevance(title, "").relevant


SERVING = "Serve large language models on GPUs with vLLM, improving throughput."


def test_inference_infrastructure_role_qualifies_without_agent_terms():
    assert assess_relevance("Staff Software Engineer, Model Serving", SERVING).reason == "inference infrastructure role"
    assert assess_relevance("Member of Technical Staff, Model Efficiency", SERVING).relevant


@pytest.mark.parametrize(
    ("title", "body"),
    [
        ("Software Engineer, Inference", "We build large language models. You will own billing."),
        ("Software Engineer, Inference", "Run causal inference on GPUs for throughput forecasts."),
        ("Software Engineer, Payments", SERVING),
        ("Inference Sales Engineer", SERVING),
    ],
)
def test_inference_infrastructure_needs_title_model_and_serving_stack(title, body):
    assert not assess_relevance(title, body).relevant


@pytest.mark.parametrize(
    "title",
    [
        "Sr. Staff Certification Platform Engineer",
        "SAP Technical Lead",
        "AV Engineer, Platform & Automation",
        "Staff+ Software Engineer, People Products",
        "Software Engineer, Workplace Systems",
        "Senior Software Engineer, Digital Employee Experience",
        "Senior Backend Engineer, Enterprise Readiness & Identity",
        "Software Engineer, Trust & Safety",
        "Site Reliability Engineer, AI Systems",
        "Senior Software Engineer, Full-stack",
    ],
)
def test_internal_and_operations_roles_stay_off(title):
    assert assess_relevance(title, REAL).reason == "domain title"


@pytest.mark.parametrize(
    "title",
    [
        "Agent Identity Engineer",
        "Site Reliability Engineer, Agent Platform",
        "Senior Fullstack Engineer, AI Observability & Evals Platform",
    ],
)
def test_the_exclusions_leave_agent_titles_and_product_fullstack_roles(title):
    assert assess_relevance(title, REAL).relevant


@pytest.mark.parametrize(
    ("text", "tagged"),
    [
        ("You will write evals for agents.", True),
        ("Own our evaluation harness.", True),
        ("Experience with LLM evaluation.", True),
        ("We evaluate every application fairly.", False),
        ("Pre-sales evaluation and a well-evaluated process.", False),
    ],
)
def test_evals_tag_needs_more_than_the_word_evaluate(text, tagged):
    assert ("Evals" in extract_tags("Engineer", text)) is tagged


def test_safety_and_evaluation_in_the_text_do_not_make_an_evals_role():
    body = "We care about AI safety. Every application gets a fair evaluation. You will build agents and workflows."
    assert classify_category("Software Engineer", body) == "agent-orchestration"


@pytest.mark.parametrize("title", ["Research Engineer, Safety", "Engineer, Model Evaluations", "Evals Engineer"])
def test_the_same_words_in_a_title_still_do(title):
    assert classify_category(title, "You will build agents.") == "evals-observability"


ORCHESTRATION_BODY = "You will build agentic workflows: agents that handle planning and orchestration."
MULTI_AGENT_BODY = (
    "Design multi-agent systems. You will own multi-agent coordination and how multiple agents hand off work. "
) + ORCHESTRATION_BODY


@pytest.mark.parametrize(
    "title",
    ["Multi-Agent Systems Engineer", "Software Engineer, Multiagent", "Lead Multi-Agent Systems Architect"],
)
def test_a_multi_agent_title_is_filed_under_multi_agent_systems(title):
    assert classify_category(title, ORCHESTRATION_BODY) == "multi-agent-systems"


@pytest.mark.parametrize("title", ["Software Engineer", "Software Engineer, Agents"])
def test_a_posting_that_keeps_naming_multi_agent_work_is_filed_there(title):
    assert classify_category(title, MULTI_AGENT_BODY) == "multi-agent-systems"


@pytest.mark.parametrize(
    "body",
    [
        "We build multi-agent products. " + ORCHESTRATION_BODY,
        "Experience with CrewAI, AutoGen or multi-agent frameworks. " + ORCHESTRATION_BODY,
    ],
)
def test_a_passing_multi_agent_mention_does_not_move_a_role(body):
    assert classify_category("Software Engineer", body) == "agent-orchestration"


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Inference Engineer, Multi-Agent", "local-llm-infra"),
        ("Evals Engineer", "evals-observability"),
        ("Software Engineer, Agent Memory", "retrieval-memory"),
        ("Agent Platform Engineer", "agent-orchestration"),
    ],
)
def test_a_title_naming_other_work_keeps_its_category(title, expected):
    assert classify_category(title, MULTI_AGENT_BODY) == expected
