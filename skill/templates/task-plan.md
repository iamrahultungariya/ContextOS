# Task Plan: {{task_id}}

**Project:** `{{project_id}}`  
**Objective:** {{objective}}  
**Mode:** `{{execution_mode}}`  
**Execution:** Single-Model Sequential (Zero Subagents)

---

## Stages

{% for stage in stages %}
### Stage {{stage.stage_id}}: {{stage.name}}
- **Dependencies:** {{stage.dependencies}}
- **Status:** `{{stage.status}}`
- **Verification Criteria:** {{stage.criteria}}
{% endfor %}
