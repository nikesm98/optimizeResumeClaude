"""Plain-code checks that a draft says only what the approved profile supports.

The AI is asked to follow the rules; this file is what enforces them.
"""
import re

from .store import approved_facts

# name -> other spellings. Names in CASED are ordinary words too, so case must match.
TECH = {name: [] for name in """
Python Java Kotlin TypeScript JavaScript C# Scala Ruby PHP Perl MATLAB Dart Elixir Haskell Bash PowerShell SQL
NestJS Express.js FastAPI Django Flask Jersey Hibernate Laravel Rails ASP.NET Quarkus Micronaut GraphQL gRPC OData
Angular React Vue Svelte Next.js Redux jQuery Tailwind Bootstrap HTML CSS Webpack Vite Flutter Electron
MongoDB PostgreSQL MySQL Oracle SQLite DynamoDB Cassandra Redis Elasticsearch Neo4j Snowflake BigQuery Redshift Firestore
Realm Amplify Firebase Supabase Kafka RabbitMQ BullMQ Celery Airflow Spark Hadoop Flink Databricks dbt Kinesis
Docker Kubernetes Terraform Ansible Jenkins GitLab CircleCI ArgoCD Istio Rancher Apigee OpenShift CloudBees Nginx
AWS Azure GCP Lambda EC2 EKS ECS CloudFormation Prometheus Grafana Datadog Splunk OpenTelemetry Linux
PyTorch TensorFlow Keras scikit-learn Pandas NumPy LangChain LangGraph LlamaIndex ChromaDB Pinecone RAG MLOps
Jest Vitest Mocha Cypress Playwright Selenium Pytest JUnit WebSockets JWT OAuth SAML SAP Salesforce Mixpanel Instabug
Cognite Pydantic Jira
""".split()}
TECH.update({
    "Node.js": ["NodeJS", "Node"], "Spring Boot": ["SpringBoot"], "React Native": [], "GitHub Actions": [],
    "Azure DevOps": [], "Go": ["Golang"], "Rust": [], "Swift": [], "Helm": [], "C++": ["CPP"], "SOAP": [],
    ".NET": [], "R": [], "Power BI": ["PowerBI"], "Tableau": [], "Apache Beam": [],
})
TECH["Kubernetes"] += ["K8s"]
TECH["GCP"] += ["Google Cloud"]
TECH["Express.js"] += ["ExpressJS"]
TECH["React"] += ["React.js", "ReactJS"]
TECH["PostgreSQL"] += ["Postgres"]
TECH["RAG"] += ["retrieval-augmented generation"]
TECH["Bash"] += ["Shell script", "Shell scripts", "Shell scripting"]
TECH["GitLab"] += ["GitLab CI"]
CASED = {"Go", "R", "Rust", "Swift", "Helm", "Realm", "Amplify", "Express.js", "Node.js", "Spark", "Flink", "Oracle",
         "Lambda", "Dart", "Ruby", "Rails", "Flask", "Celery", "Electron", "Jersey", "Jest", "Mocha", "Pinecone",
         "SOAP", "Bootstrap", "Scala", "Snowflake", "RAG", "SAP", "React"}


def mentions(term, text, cased=False):
    pattern = r"(?<![A-Za-z0-9])" + re.escape(term).replace(r"\ ", r"[\s-]+") + r"(?![A-Za-z0-9+#])"
    return re.search(pattern, text, 0 if cased else re.I) is not None


def tech_in(text):
    found = {name for name, more in TECH.items()
             if any(mentions(x, text, name in CASED) for x in [name, *more])}
    if "React Native" in found and not mentions("React", re.sub(r"React[\s-]+Native", "", text), True):
        found.discard("React")
    return found


def numbers_in(text):
    """Digits that state a quantity; digits inside names such as EC2 or K8s do not count."""
    return {n.replace(",", "") for n in re.findall(r"(?<![A-Za-z0-9.])\d[\d,]*(?:\.\d+)?(?![A-Za-z]*\d)", text)}


class Truth:
    """What the approved profile supports, overall and per job or project."""

    def __init__(self, prof):
        self.entries = {e["id"]: e for e in prof["entries"]}
        self.facts = {f["id"]: f for f in approved_facts(prof)}
        self.skills = {s["name"].lower(): s["name"] for s in prof["skills"]}
        self.gaps = [g.lower() for g in prof["known_gaps"]]
        certs = " ; ".join(prof["certifications"])
        self.text = " ; ".join([f["text"] for f in self.facts.values()] + list(self.skills.values()) + [certs]
                               + [t for e in prof["entries"] for t in e.get("stack", [])])
        self.tech = tech_in(self.text)
        self.numbers = numbers_in(self.text)

    def entry_text(self, entry_id):
        entry = self.entries[entry_id]
        return " ; ".join([f["text"] for f in self.facts.values() if f["entry"] == entry_id]
                          + entry.get("stack", []) + [entry["title"], entry.get("subtitle", "")])

    def supports(self, term):
        if term.lower() in self.gaps:
            return False
        named = tech_in(term)
        return bool(named & self.tech) if named else mentions(term, self.text)


def issue(level, where, message):
    return {"level": level, "where": where, "message": message}


MAX_BULLET = 118  # characters that fit on one printed line
MAX_TECH = 88  # the same, after the "Technologies / Skills Used:" label


def clean_draft(draft, truth):
    """Fix in code whatever does not need judgement. Returns notes on what was dropped."""
    notes = []

    def tidy(value):
        if isinstance(value, str):
            value = re.sub(r"(?<=\d)\s*[–—]\s*(?=\d)", "-", value)
            return re.sub(r"\s+", " ", re.sub(r"\s*[–—]\s*", ", ", value)).strip()
        if isinstance(value, list):
            return [tidy(v) for v in value]
        return {k: tidy(v) for k, v in value.items()} if isinstance(value, dict) else value

    draft = tidy(draft)
    entries, seen = [], set()
    for entry in draft["entries"]:
        if entry["entry_id"] not in truth.entries or entry["entry_id"] in seen:
            continue
        seen.add(entry["entry_id"])
        allowed = {t.lower(): t for t in truth.entries[entry["entry_id"]].get("stack", [])}
        for item in entry["tech"]:
            if item.lower() not in allowed:
                notes.append(f"Removed {item} from the technologies of {truth.entries[entry['entry_id']]['title']}: not recorded there.")
        entry["tech"] = list(dict.fromkeys(allowed[t.lower()] for t in entry["tech"] if t.lower() in allowed))
        while len(", ".join(entry["tech"])) > MAX_TECH:
            entry["tech"].pop()  # least relevant last; keeps the list on one line
        entries.append(entry)
    draft["entries"] = entries
    used = set()
    for group in draft["skills"]:
        keep = []
        for item in group["items"]:
            name = truth.skills.get(item.lower())
            if not name:
                notes.append(f"Removed {item} from Skills: not in your profile.")
            elif name not in used:
                used.add(name)
                keep.append(name)
        group["items"] = keep
    draft["skills"] = [g for g in draft["skills"] if g["items"]]
    return draft, notes


def check_draft(draft, truth, jd_text=""):
    found = []

    def claims(where, text, numbers, tech, source):
        for n in sorted(numbers_in(text) - numbers):
            found.append(issue("error", where, f'The number "{n}" is not in {source}.'))
        for t in sorted(tech_in(text) - tech):
            found.append(issue("error", where, f"{t} is not in {source}."))

    claims("headline", draft["headline"], truth.numbers, truth.tech, "your approved facts")
    claims("summary", draft["summary"], truth.numbers, truth.tech, "your approved facts")
    present = {e["entry_id"] for e in draft["entries"]}
    for entry_id, entry in truth.entries.items():
        if entry["type"] in ("job", "internship") and entry_id not in present:
            found.append(issue("error", "entries", f"{entry['org']} ({entry_id}) is missing from the CV."))
    for entry in draft["entries"]:
        entry_id = entry["entry_id"]
        text = truth.entry_text(entry_id)
        for i, bullet in enumerate(entry["bullets"]):
            where = f"{entry_id}.{i}"
            cited = [truth.facts[f] for f in bullet["fact_ids"] if f in truth.facts]
            if not any(f["entry"] == entry_id for f in cited):
                found.append(issue("error", where, "No approved fact from this job or project backs this line."))
            own = " ".join(f["text"] for f in cited if f["entry"] == entry_id)
            claims(where, bullet["text"], numbers_in(own), tech_in(text), "the facts recorded for this job or project")
            if len(bullet["text"]) > MAX_BULLET:
                found.append(issue("long", where, f"{len(bullet['text'])} characters; one line holds about {MAX_BULLET}."))
        stack = {t.lower() for t in truth.entries[entry_id].get("stack", [])}
        for item in entry["tech"]:
            if item.lower() not in stack:
                found.append(issue("error", f"{entry_id}.tech", f"{item} is not recorded for this job or project."))
    for group in draft["skills"]:
        for item in group["items"]:
            if item.lower() not in truth.skills:
                found.append(issue("error", "skills", f"{item} is not in your profile's skills."))
    letter = draft.get("letter")
    if letter:
        for i, bullet in enumerate(letter["bullets"]):
            claims(f"letter.bullets.{i}", f"{bullet['label']}: {bullet['text']}", truth.numbers, truth.tech, "your approved facts")
        for part in ("opening", "motivation", "closing"):
            for n in sorted(numbers_in(letter[part]) - truth.numbers - numbers_in(jd_text)):
                found.append(issue("error", f"letter.{part}", f'The number "{n}" is not in your facts or the posting.'))
            for t in sorted(tech_in(letter[part]) - truth.tech):
                found.append(issue("warning", f"letter.{part}", f"Mentions {t}, which is not in your profile. Make sure it does not read as your experience."))
        for n in sorted(numbers_in(letter["gaps"]) - truth.numbers - numbers_in(jd_text)):
            found.append(issue("error", "letter.gaps", f'The number "{n}" is not in your facts or the posting.'))
    if jd_text:
        found += copied_phrases(draft, jd_text)
    return found


def draft_texts(draft):
    yield "headline", draft["headline"]
    yield "summary", draft["summary"]
    for entry in draft["entries"]:
        for i, bullet in enumerate(entry["bullets"]):
            yield f"{entry['entry_id']}.{i}", bullet["text"]
    if draft.get("letter"):
        for part in ("opening", "motivation", "gaps", "closing"):
            yield f"letter.{part}", draft["letter"][part]
        for i, bullet in enumerate(draft["letter"]["bullets"]):
            yield f"letter.bullets.{i}", bullet["text"]


def copied_phrases(draft, jd_text, size=6):
    words = lambda t: re.findall(r"[a-z0-9+#.]+", t.lower())
    jd = words(jd_text)
    runs = {tuple(jd[i:i + size]) for i in range(len(jd) - size + 1)}
    out = []
    for where, text in draft_texts(draft):
        mine = words(text)
        for i in range(len(mine) - size + 1):
            if tuple(mine[i:i + size]) in runs:
                out.append(issue("warning", where, f'Copied from the posting: "{" ".join(mine[i:i + size])}".'))
                break
    return out


def drop_unsupported(draft, issues):
    """Last resort after a failed repair: remove CV and letter bullets that still have errors."""
    bad = {i["where"] for i in issues if i["level"] == "error"}
    dropped = []
    for entry in draft["entries"]:
        keep = []
        for i, bullet in enumerate(entry["bullets"]):
            (dropped if f"{entry['entry_id']}.{i}" in bad else keep).append(bullet)
        entry["bullets"] = keep
    if draft.get("letter"):
        rows = draft["letter"]["bullets"]
        dropped += [b for i, b in enumerate(rows) if f"letter.bullets.{i}" in bad]
        draft["letter"]["bullets"] = [b for i, b in enumerate(rows) if f"letter.bullets.{i}" not in bad]
    draft["entries"] = [e for e in draft["entries"] if e["bullets"]]
    return [f"Removed an unsupported line: {b['text']}" for b in dropped]
