"""
Normalization and deduplication for company names,
tech stack entries, and keywords.
"""

import re
from slugify import slugify
from rapidfuzz import fuzz, process

# ── Company name normalization ───────────────────────

COMPANY_ALIASES = {
    "openai":          "OpenAI",
    "open ai":         "OpenAI",
    "google":          "Google",
    "google llc":      "Google",
    "alphabet":        "Google",
    "alphabet inc":    "Google",
    "meta":            "Meta",
    "facebook":        "Meta",
    "meta platforms":  "Meta",
    "amazon":          "Amazon",
    "amazon.com":      "Amazon",
    "aws":             "Amazon Web Services",
    "amazon web services": "Amazon Web Services",
    "microsoft":       "Microsoft",
    "msft":            "Microsoft",
    "apple":           "Apple",
    "apple inc":       "Apple",
    "netflix":         "Netflix",
    "nflx":            "Netflix",
    "stripe":          "Stripe",
    "stripe inc":      "Stripe",
    "anthropic":       "Anthropic",
    "deepmind":        "Google DeepMind",
    "google deepmind": "Google DeepMind",
    "nvidia":          "NVIDIA",
    "nvda":            "NVIDIA",
    "salesforce":      "Salesforce",
    "crm":             "Salesforce",
    "hubspot":         "HubSpot",
    "hub spot":        "HubSpot",
    "datadog":         "Datadog",
    "ddog":            "Datadog",
    "snowflake":       "Snowflake",
    "snow":            "Snowflake",
    "databricks":      "Databricks",
    "palantir":        "Palantir",
    "pltr":            "Palantir",
    "confluent":       "Confluent",
    "hashicorp":       "HashiCorp",
    "gitlab":          "GitLab",
    "github":          "GitHub",
    "vercel":          "Vercel",
    "cloudflare":      "Cloudflare",
    "twilio":          "Twilio",
    "okta":            "Okta",
    "pagerduty":       "PagerDuty",
    "figma":           "Figma",
    "notion":          "Notion",
    "linear":          "Linear",
    "airtable":        "Airtable",
    "retool":          "Retool",
    "rippling":        "Rippling",
    "brex":            "Brex",
    "ramp":            "Ramp",
    "plaid":           "Plaid",
    "coinbase":        "Coinbase",
    "robinhood":       "Robinhood",
    "doordash":        "DoorDash",
    "door dash":       "DoorDash",
    "instacart":       "Instacart",
    "lyft":            "Lyft",
    "uber":            "Uber",
    "airbnb":          "Airbnb",
    "air bnb":         "Airbnb",
    "spotify":         "Spotify",
    "shopify":         "Shopify",
    "twitch":          "Twitch",
    "discord":         "Discord",
    "slack":           "Slack",
    "zoom":            "Zoom",
    "zoom video":      "Zoom",
    "atlassian":       "Atlassian",
    "jetbrains":       "JetBrains",
}

STRIP_SUFFIXES = re.compile(
    r'\b(inc\.?|llc\.?|ltd\.?|corp\.?|co\.?|plc\.?|gmbh|'
    r'technologies|technology|tech|solutions|systems|group|'
    r'holdings|global|international|services|software)\b',
    re.IGNORECASE
)


def normalize_company_name(raw: str) -> tuple[str, str]:
    """
    Returns (canonical_name, slug).
    canonical_name: human display name e.g. "Stripe"
    slug: URL-safe key e.g. "stripe"
    """
    if not raw:
        return ("Unknown", "unknown")

    cleaned = raw.strip()
    lower = cleaned.lower()
    if lower in COMPANY_ALIASES:
        canonical = COMPANY_ALIASES[lower]
        return (canonical, slugify(canonical))

    stripped = STRIP_SUFFIXES.sub('', cleaned).strip().rstrip(',').strip()
    lower_stripped = stripped.lower()
    if lower_stripped in COMPANY_ALIASES:
        canonical = COMPANY_ALIASES[lower_stripped]
        return (canonical, slugify(canonical))

    canonical = stripped.title() if stripped else cleaned.title()
    return (canonical, slugify(canonical))


def fuzzy_match_company(name: str, existing_slugs: list[str],
                        threshold: int = 88) -> str | None:
    """
    Returns the best matching existing slug if similarity >= threshold,
    else None. Catches near-duplicates like "Stripe Inc." vs "Stripe".
    """
    if not existing_slugs:
        return None
    result = process.extractOne(
        slugify(name), existing_slugs,
        scorer=fuzz.token_sort_ratio
    )
    if result and result[1] >= threshold:
        return result[0]
    return None


# ── Tech stack normalization ─────────────────────────

TECH_CANONICAL = {
    # Languages
    "python":        ("Python",     "language"),
    "python3":       ("Python",     "language"),
    "javascript":    ("JavaScript", "language"),
    "js":            ("JavaScript", "language"),
    "typescript":    ("TypeScript", "language"),
    "ts":            ("TypeScript", "language"),
    "golang":        ("Go",         "language"),
    "go":            ("Go",         "language"),
    "rust":          ("Rust",       "language"),
    "java":          ("Java",       "language"),
    "c++":           ("C++",        "language"),
    "cpp":           ("C++",        "language"),
    "c#":            ("C#",         "language"),
    "csharp":        ("C#",         "language"),
    "ruby":          ("Ruby",       "language"),
    "kotlin":        ("Kotlin",     "language"),
    "swift":         ("Swift",      "language"),
    "scala":         ("Scala",      "language"),
    "php":           ("PHP",        "language"),
    "r":             ("R",          "language"),
    "elixir":        ("Elixir",     "language"),
    "haskell":       ("Haskell",    "language"),
    # Frontend
    "react":         ("React",      "framework"),
    "react.js":      ("React",      "framework"),
    "reactjs":       ("React",      "framework"),
    "vue":           ("Vue.js",     "framework"),
    "vue.js":        ("Vue.js",     "framework"),
    "angular":       ("Angular",    "framework"),
    "next.js":       ("Next.js",    "framework"),
    "nextjs":        ("Next.js",    "framework"),
    "svelte":        ("Svelte",     "framework"),
    "tailwind":      ("Tailwind CSS", "framework"),
    "tailwindcss":   ("Tailwind CSS", "framework"),
    "graphql":       ("GraphQL",    "framework"),
    # Backend
    "node.js":       ("Node.js",    "framework"),
    "nodejs":        ("Node.js",    "framework"),
    "node":          ("Node.js",    "framework"),
    "django":        ("Django",     "framework"),
    "fastapi":       ("FastAPI",    "framework"),
    "flask":         ("Flask",      "framework"),
    "rails":         ("Ruby on Rails", "framework"),
    "spring":        ("Spring",     "framework"),
    "spring boot":   ("Spring Boot", "framework"),
    "express":       ("Express.js", "framework"),
    "express.js":    ("Express.js", "framework"),
    "grpc":          ("gRPC",       "framework"),
    # Data / ML
    "pytorch":       ("PyTorch",    "ml"),
    "tensorflow":    ("TensorFlow", "ml"),
    "tf":            ("TensorFlow", "ml"),
    "scikit-learn":  ("scikit-learn", "ml"),
    "sklearn":       ("scikit-learn", "ml"),
    "hugging face":  ("Hugging Face", "ml"),
    "huggingface":   ("Hugging Face", "ml"),
    "pandas":        ("pandas",     "data"),
    "spark":         ("Apache Spark", "data"),
    "apache spark":  ("Apache Spark", "data"),
    "kafka":         ("Apache Kafka", "data"),
    "apache kafka":  ("Apache Kafka", "data"),
    "airflow":       ("Apache Airflow", "data"),
    "dbt":           ("dbt",        "data"),
    "snowflake":     ("Snowflake",  "data"),
    "bigquery":      ("BigQuery",   "data"),
    "redshift":      ("Redshift",   "data"),
    "databricks":    ("Databricks", "data"),
    "looker":        ("Looker",     "data"),
    "tableau":       ("Tableau",    "data"),
    "fivetran":      ("Fivetran",   "data"),
    # Infra / Cloud
    "aws":           ("AWS",        "infra"),
    "amazon web services": ("AWS",  "infra"),
    "gcp":           ("GCP",        "infra"),
    "google cloud":  ("GCP",        "infra"),
    "azure":         ("Azure",      "infra"),
    "kubernetes":    ("Kubernetes", "infra"),
    "k8s":           ("Kubernetes", "infra"),
    "docker":        ("Docker",     "infra"),
    "terraform":     ("Terraform",  "infra"),
    "helm":          ("Helm",       "infra"),
    "datadog":       ("Datadog",    "infra"),
    "grafana":       ("Grafana",    "infra"),
    "prometheus":    ("Prometheus", "infra"),
    "elasticsearch": ("Elasticsearch", "infra"),
    "elastic":       ("Elasticsearch", "infra"),
    "redis":         ("Redis",      "infra"),
    "postgres":      ("PostgreSQL", "infra"),
    "postgresql":    ("PostgreSQL", "infra"),
    "mysql":         ("MySQL",      "infra"),
    "mongodb":       ("MongoDB",    "infra"),
    "dynamodb":      ("DynamoDB",   "infra"),
    "cassandra":     ("Cassandra",  "infra"),
    # Tools
    "git":           ("Git",        "tool"),
    "github":        ("GitHub",     "tool"),
    "gitlab":        ("GitLab",     "tool"),
    "jira":          ("Jira",       "tool"),
    "figma":         ("Figma",      "tool"),
    "jenkins":       ("Jenkins",    "tool"),
    "circleci":      ("CircleCI",   "tool"),
    "github actions": ("GitHub Actions", "tool"),
    "pagerduty":     ("PagerDuty",  "tool"),
    "splunk":        ("Splunk",     "tool"),
    "vault":         ("HashiCorp Vault", "tool"),
    "consul":        ("Consul",     "tool"),
}


def normalize_technology(raw: str) -> tuple[str, str] | None:
    """Returns (canonical_name, category) or None if not recognized."""
    key = raw.strip().lower()
    return TECH_CANONICAL.get(key, None)


# ── Keyword normalization ────────────────────────────

STOP_WORDS = {
    "the", "and", "for", "are", "but", "not", "you", "all", "any",
    "can", "her", "was", "one", "our", "out", "day", "get", "has",
    "him", "his", "how", "its", "may", "new", "now", "old", "see",
    "two", "who", "boy", "did", "its", "let", "put", "say", "she",
    "too", "use", "with", "have", "this", "will", "your", "from",
    "they", "know", "want", "been", "good", "much", "some", "time",
    "very", "when", "come", "here", "just", "like", "long", "make",
    "many", "more", "only", "over", "such", "take", "than", "them",
    "then", "well", "were", "what", "work", "role", "team",
    "experience", "years", "strong", "ability", "skills", "skill",
    "working", "including", "preferred", "required", "responsibilities",
    "qualifications", "minimum", "salary", "benefits", "equal",
    "opportunity", "employer", "job", "position", "candidate",
}


def extract_keywords(text: str, top_n: int = 25) -> list[str]:
    """
    Extract top N meaningful keywords from JD text.
    Returns list sorted by frequency descending.
    """
    words = re.findall(r'\b[a-zA-Z][a-zA-Z+#.]{2,}\b', text)
    freq: dict[str, int] = {}
    for w in words:
        lower = w.lower()
        if lower not in STOP_WORDS and len(lower) > 2:
            freq[lower] = freq.get(lower, 0) + 1

    sorted_words = sorted(freq.items(), key=lambda x: x[1], reverse=True)
    return [w for w, _ in sorted_words[:top_n]]
