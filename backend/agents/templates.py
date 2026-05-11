"""
Two pre-built workflow templates as required by the spec.

Template 1: Research + Report
  Researcher agent gathers info → Writer agent produces a report

Template 2: Triage + Respond
  Triage agent classifies incoming message → Router sends to Specialist or Telegram
"""

TEMPLATES = [
    {
        "name": "Research & Report",
        "template_name": "research_report",
        "description": "A Researcher agent gathers information from the web, then a Writer agent produces a structured report.",
        "is_template": True,
        "graph_spec": {
            "nodes": [
                {"id": "start", "type": "start", "label": "Start", "position": {"x": 340, "y": 40}},
                {
                    "id": "researcher",
                    "type": "agent",
                    "label": "Researcher",
                    "agent_id": None,  # filled at instantiation
                    "position": {"x": 200, "y": 160},
                    "data": {
                        "suggested_role": "Research Specialist",
                        "suggested_tools": ["web_search"],
                        "suggested_prompt": "You are a thorough research specialist. Given a topic, search the web and gather comprehensive, factual information. Return structured findings with sources.",
                    },
                },
                {
                    "id": "writer",
                    "type": "agent",
                    "label": "Writer",
                    "agent_id": None,
                    "position": {"x": 480, "y": 160},
                    "data": {
                        "suggested_role": "Report Writer",
                        "suggested_tools": [],
                        "suggested_prompt": "You are an expert report writer. Given research findings, produce a clear, well-structured markdown report with sections, key insights, and a conclusion.",
                    },
                },
                {"id": "end", "type": "end", "label": "End", "position": {"x": 340, "y": 300}},
            ],
            "edges": [
                {"id": "e1", "source": "start", "target": "researcher"},
                {"id": "e2", "source": "researcher", "target": "writer"},
                {"id": "e3", "source": "writer", "target": "end"},
            ],
        },
    },
    {
        "name": "Triage & Respond",
        "template_name": "triage_respond",
        "description": "A Triage agent classifies incoming requests, then routes to a Specialist for detailed handling or sends a quick reply via Telegram.",
        "is_template": True,
        "graph_spec": {
            "nodes": [
                {"id": "start", "type": "start", "label": "Start", "position": {"x": 340, "y": 40}},
                {
                    "id": "triage",
                    "type": "agent",
                    "label": "Triage",
                    "agent_id": None,
                    "position": {"x": 340, "y": 150},
                    "data": {
                        "suggested_role": "Triage Classifier",
                        "suggested_tools": [],
                        "suggested_prompt": "You are a triage agent. Classify the incoming request as either 'complex' (needs specialist research) or 'simple' (can be answered directly). Output ONLY the word 'complex' or 'simple', then a newline, then your reasoning.",
                    },
                },
                {
                    "id": "specialist",
                    "type": "agent",
                    "label": "Specialist",
                    "agent_id": None,
                    "position": {"x": 180, "y": 290},
                    "data": {
                        "suggested_role": "Domain Specialist",
                        "suggested_tools": ["web_search", "send_telegram"],
                        "suggested_prompt": "You are a specialist agent. Deeply analyze the request, research if needed, and produce a detailed expert response. Then use send_telegram to deliver your answer to the user.",
                    },
                },
                {
                    "id": "responder",
                    "type": "agent",
                    "label": "Quick Responder",
                    "agent_id": None,
                    "position": {"x": 500, "y": 290},
                    "data": {
                        "suggested_role": "Quick Responder",
                        "suggested_tools": ["send_telegram"],
                        "suggested_prompt": "You are a quick response agent. Give a concise, helpful answer to simple requests and use send_telegram to deliver it immediately.",
                    },
                },
                {"id": "end", "type": "end", "label": "End", "position": {"x": 340, "y": 430}},
            ],
            "edges": [
                {"id": "e1", "source": "start", "target": "triage"},
                {
                    "id": "e2",
                    "source": "triage",
                    "target": "specialist",
                    "condition": "'complex' in results.get('triage', '').lower()",
                    "label": "complex",
                },
                {
                    "id": "e3",
                    "source": "triage",
                    "target": "responder",
                    "condition": "'complex' not in results.get('triage', '').lower()",
                    "label": "simple",
                },
                {"id": "e4", "source": "specialist", "target": "end"},
                {"id": "e5", "source": "responder", "target": "end"},
            ],
        },
    },
]
