# Chat State Template

```yaml
chat_id: {{chat_id}}
project_id: {{project_id}}

objective: {{objective}}

context:
  current_stage: {{current_stage}}

completed:
{% for item in completed %}
  - {{item}}
{% endfor %}

pending:
{% for item in pending %}
  - {{item}}
{% endfor %}

decisions:
{% for decision in decisions %}
  - {{decision}}
{% endfor %}

constraints:
{% for constraint in constraints %}
  - {{constraint}}
{% endfor %}

blockers:
{% for blocker in blockers %}
  - {{blocker}}
{% endfor %}

next_action: {{next_action}}

last_checkpoint: {{last_checkpoint}}
```
