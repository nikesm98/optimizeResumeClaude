import os
import sys
import tempfile
from pathlib import Path

os.environ["RESUME_DATA"] = tempfile.mkdtemp(prefix="resume-tests-")  # never the real data/
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from app import store

PROFILE = {
    "identity": {"name": "Asha Rao", "phone": "+91 90000 00000", "email": "asha@example.com",
                 "linkedin": "linkedin.com/in/asha", "github": "github.com/asha", "location": "Pune, India"},
    "entries": [
        {"id": "acme", "type": "job", "title": "Engineer", "org": "Acme", "subtitle": "", "location": "Pune",
         "dates": "Jan 2024 - Present", "stack": ["Java", "Docker"]},
        {"id": "shop", "type": "project", "title": "Shop", "org": "", "subtitle": "Store & more", "location": "",
         "dates": "May 2025 - Jul 2025", "stack": ["Python", "Kafka"]}],
    "facts": [
        {"id": "f1", "entry": "acme", "text": "Built 5 Java services, cutting errors by ~20%.", "status": "approved", "source": ""},
        {"id": "f2", "entry": "shop", "text": "Built a Python shop with Kafka events.", "status": "approved", "source": ""},
        {"id": "f3", "entry": "acme", "text": "Ran Terraform for 99 servers.", "status": "pending", "source": ""}],
    "skills": [{"name": "Java", "used": "at work"}, {"name": "Python", "used": ""}, {"name": "Kafka", "used": ""}],
    "known_gaps": ["Jenkins"], "do_not_claim": [],
    "education": [{"school": "Pune University", "location": "Pune", "dates": "Aug 2020 - Jul 2024", "degree": "B.E.", "result": "8.1"}],
    "certifications": ["Cloud Basics (2024)"]}


@pytest.fixture
def prof():
    store.save_profile(PROFILE)
    return store.profile()


@pytest.fixture
def draft():
    return {"headline": "Java Engineer", "summary": "Engineer who builds Java services.",
            "entries": [{"entry_id": "acme", "bullets": [{"text": "Built 5 Java services, cutting errors by ~20%.", "fact_ids": ["f1"]}], "tech": ["Java"]},
                        {"entry_id": "shop", "bullets": [{"text": "Built a Python shop with Kafka events.", "fact_ids": ["f2"]}], "tech": ["Kafka"]}],
            "skills": [{"label": "Languages", "items": ["Java", "Python"]}],
            "letter": {"opening": "I am applying for the role.", "motivation": "I like building services.",
                       "bullets": [{"label": "Services", "text": "5 Java services with ~20% fewer errors.", "fact_ids": ["f1"]}],
                       "gaps": "Jenkins would be new to me.", "closing": "I would welcome a talk."}}
