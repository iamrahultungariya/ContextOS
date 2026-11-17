# Project State: {{project_name}}

**Project ID:** `{{project_id}}`  
**Generated:** `{{timestamp}}`  
**Status:** `{{status}}`

---

## 1. Project Overview & Architecture
{{project_description}}

### Architecture Facts
{% for fact in facts %}
- **{{fact.content}}** (Category: `{{fact.category}}`, Verification: `{{fact.verification_status}}`, Confidence: {{fact.confidence}})
{% endfor %}

---

## 2. Active Architectural Decisions
{% for decision in decisions %}
- **Decision:** {{decision.decision}}
  - **Rationale:** {{decision.rationale}}
  - **Status:** `{{decision.status}}`
{% endfor %}

---

## 3. Tasks & Milestones
{% for task in tasks %}
- **Task `{{task.task_id}}`:** {{task.objective}} (Status: `{{task.status}}`)
{% endfor %}
