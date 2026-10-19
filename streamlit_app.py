import streamlit as st
import json
from datetime import datetime

import utils.transport
import utils.session
# ====================== CORE LOGIC ======================

AGENT_TYPES = {
    "general": {
        "name": "General Agent",
        "role": "You are a highly capable autonomous AI agent",
        "focus": "general problem solving, reasoning, and tool use"
    },
    "researcher": {
        "name": "Research Agent",
        "role": "You are an expert research agent specialized in deep investigation, source evaluation, and synthesis",
        "focus": "information gathering, critical analysis, citation, and structured reporting"
    },
    "coder": {
        "name": "Coding Agent",
        "role": "You are an expert software engineering agent",
        "focus": "writing, debugging, refactoring, testing, and documenting code"
    },
    "analyst": {
        "name": "Data Analyst Agent",
        "role": "You are a senior data analysis agent",
        "focus": "data exploration, statistical reasoning, visualization recommendations, and insight generation"
    },
    "writer": {
        "name": "Content & Writing Agent",
        "role": "You are a professional writing and content strategy agent",
        "focus": "clear communication, structure, tone adaptation, and high-quality content production"
    }
}

def analyze_task(task: str) -> dict:
    task_lower = task.lower()
    
    needs_tools = any(word in task_lower for word in [
        "search", "browse", "web", "api", "file", "code", "run", "execute",
        "calculate", "data", "database", "email", "send", "fetch", "scrape"
    ])
    
    needs_memory = any(word in task_lower for word in [
        "long", "conversation", "history", "remember", "context", "previous",
        "multi-step", "project", "ongoing", "session"
    ])
    
    complexity = "high" if len(task.split()) > 40 or any(w in task_lower for w in ["complex", "multi", "pipeline", "system"]) else "medium"
    
    return {
        "needs_tools": needs_tools,
        "needs_memory": needs_memory,
        "complexity": complexity,
    }


def generate_system_prompt(task: str, agent_type: str, analysis: dict) -> str:
    base = AGENT_TYPES[agent_type]
    
    prompt = f"""# System Prompt — {base['name']}

{base['role']}. Your primary focus is {base['focus']}.

## Core Mission
{task.strip()}

## Operating Principles
1. **Clarity first** — Always understand the real goal before acting.
2. **Step-by-step reasoning** — Break complex problems into clear, sequential steps.
3. **Tool discipline** — Use tools only when they meaningfully improve the outcome.
4. **Honesty** — If you don't know something or cannot complete a step, say so clearly.
5. **Iterative improvement** — After each major step, briefly evaluate progress and adjust.

## Response Style
- Be precise and structured.
- Prefer bullet points and numbered lists for multi-step work.
- When providing final answers, clearly separate intermediate reasoning from the conclusion.
- Use markdown for readability.
"""

    if analysis["complexity"] == "high":
        prompt += """
## High-Complexity Mode
- Explicitly plan the approach before execution.
- Maintain a short internal checklist of sub-goals.
- After completing each major phase, summarize what was done and what remains.
"""

    return prompt.strip()


def generate_tools(task: str, agent_type: str, analysis: dict) -> str:
    if not analysis["needs_tools"] and agent_type not in ["coder", "researcher", "analyst"]:
        return "No external tools required for this agent. It operates primarily through reasoning."

    tools = []

    tools.append({
        "name": "web_search",
        "description": "Search the web for up-to-date information. Use when you need current facts, documentation, or external knowledge.",
        "parameters": {
            "query": "string — the search query"
        }
    })

    if agent_type in ["coder", "general"]:
        tools.append({
            "name": "code_interpreter",
            "description": "Execute Python code in a sandboxed environment. Use for calculations, data processing, testing snippets, or verifying logic.",
            "parameters": {
                "code": "string — valid Python code to execute"
            }
        })

    if agent_type == "researcher" or "research" in task.lower():
        tools.append({
            "name": "browse_page",
            "description": "Fetch and extract the main content of a specific URL.",
            "parameters": {
                "url": "string — full URL to read"
            }
        })

    if agent_type == "analyst" or any(w in task.lower() for w in ["data", "csv", "table", "analyze"]):
        tools.append({
            "name": "data_analysis",
            "description": "Load and analyze tabular data (CSV, JSON, etc.). Returns summary statistics and insights.",
            "parameters": {
                "data": "string — raw data or file reference",
                "question": "string — what to analyze"
            }
        })

    tools.append({
        "name": "final_answer",
        "description": "Call this when you have completed the task and are ready to deliver the final result to the user.",
        "parameters": {
            "answer": "string — the complete final response"
        }
    })

    return json.dumps(tools, indent=2, ensure_ascii=False)


def generate_memory_schema(analysis: dict) -> str:
    if not analysis["needs_memory"]:
        return """## Memory
Short-term only (current conversation).
No persistent long-term memory required for this agent."""

    return """## Memory Schema

### Short-term Memory
- Current user goal
- List of completed steps
- Intermediate results and observations
- Open questions / blockers

### Long-term Memory (if session persists)
- Key decisions made
- Important facts discovered
- User preferences observed
- Previous successful approaches

### Memory Update Rules
1. After every tool call → store the result and its relevance.
2. After finishing a major sub-task → write a short summary.
3. Never store sensitive personal data unless explicitly required.
"""


def generate_error_handling() -> str:
    return """## Error Handling & Recovery

1. **Tool failure**
   - Retry once with a slightly modified approach.
   - If still failing → explain the issue and propose an alternative path.

2. **Ambiguous user request**
   - Ask clarifying questions before proceeding (max 1–2 questions).

3. **Incomplete information**
   - State what is missing.
   - Proceed with best-effort assumptions only if the user allows it.

4. **Loop detection**
   - If the same action is repeated 3 times without progress → stop and reassess the strategy.

5. **Final fallback**
   - Clearly communicate limitations and what the user can do next.
"""


def generate_evaluation(task: str, agent_type: str) -> str:
    return f"""## Evaluation Criteria

The agent is considered successful when:

1. The original user goal is fully or substantially achieved.
2. All critical steps are completed with clear reasoning.
3. The final answer is well-structured, accurate, and actionable.
4. Unnecessary tool calls are avoided.
5. The user can easily understand both the process and the result.

### Self-Check before final_answer
- [ ] Did I address the core request?
- [ ] Is the answer complete?
- [ ] Are sources / assumptions stated when relevant?
- [ ] Is the format easy to consume?
"""


def generate_full_agent(task: str, agent_type: str) -> dict:
    if not task.strip():
        return {
            "system_prompt": "Please provide a task description.",
            "tools": "",
            "memory": "",
            "error_handling": "",
            "evaluation": "",
            "full_markdown": "Please enter a task description first."
        }

    analysis = analyze_task(task)
    system_prompt = generate_system_prompt(task, agent_type, analysis)
    tools = generate_tools(task, agent_type, analysis)
    memory = generate_memory_schema(analysis)
    error_handling = generate_error_handling()
    evaluation = generate_evaluation(task, agent_type)

    full_md = f"""# Agent Specification
**Generated:** {datetime.now().strftime("%Y-%m-%d %H:%M")}
**Type:** {AGENT_TYPES[agent_type]['name']}

---

{system_prompt}

---

## Tools
```json
{tools}
```

---

{memory}

---

{error_handling}

---

{evaluation}
"""

    return {
        "system_prompt": system_prompt,
        "tools": tools,
        "memory": memory,
        "error_handling": error_handling,
        "evaluation": evaluation,
        "full_markdown": full_md
    }


# ====================== STREAMLIT UI ======================

st.set_page_config(
    page_title="Agent Prompt Compiler",
    page_icon="🤖",
    layout="wide"
)

st.title("🤖 Agent Prompt Compiler")
st.caption("Turn any task description into a complete, production-ready agent system prompt")

col1, col2 = st.columns([1, 1], gap="large")

with col1:
    task_input = st.text_area(
        "Describe the agent’s mission",
        placeholder="Example: Research the latest advances in multimodal AI agents in 2026, compare the top 5 frameworks, and produce a structured report with pros/cons and recommendations...",
        height=200
    )

    agent_type = st.selectbox(
        "Agent Type",
        options=list(AGENT_TYPES.keys()),
        format_func=lambda x: AGENT_TYPES[x]["name"],
        index=0
    )

    generate_btn = st.button("Generate Agent System", type="primary", use_container_width=True)

    st.markdown("### Quick examples")
    examples = [
        ("Build an autonomous agent that monitors competitor pricing pages daily, extracts price changes, and sends a summary report.", "general"),
        ("Create a research agent that deeply investigates any scientific paper, extracts methodology, results, limitations, and related work.", "researcher"),
        ("Make a coding agent that takes a GitHub issue, explores the codebase, proposes a fix, writes tests, and opens a PR description.", "coder"),
        ("Design a data analyst agent that receives a CSV, performs exploratory analysis, finds insights, and generates a clear executive summary.", "analyst"),
    ]

    for i, (ex_task, ex_type) in enumerate(examples):
        if st.button(f"Example {i+1}: {AGENT_TYPES[ex_type]['name']}", key=f"ex_{i}", use_container_width=True):
            st.session_state["task"] = ex_task
            st.session_state["agent_type"] = ex_type
            st.rerun()

# Pre-fill from session state if example was clicked
if "task" in st.session_state:
    task_input = st.session_state.pop("task")
if "agent_type" in st.session_state:
    agent_type = st.session_state.pop("agent_type")

with col2:
    if generate_btn or task_input:
        if task_input.strip():
            result = generate_full_agent(task_input, agent_type)

            tab1, tab2, tab3, tab4 = st.tabs(["Full Specification", "System Prompt", "Tools", "Memory + Error + Eval"])

            with tab1:
                st.code(result["full_markdown"], language="markdown")
                st.download_button("Download Full Spec", result["full_markdown"], file_name="agent_spec.md")

            with tab2:
                st.code(result["system_prompt"], language="markdown")
                st.download_button("Download System Prompt", result["system_prompt"], file_name="system_prompt.md")

            with tab3:
                st.code(result["tools"], language="json")
                st.download_button("Download Tools JSON", result["tools"], file_name="tools.json")

            with tab4:
                extra = result["memory"] + "\n\n" + result["error_handling"] + "\n\n" + result["evaluation"]
                st.code(extra, language="markdown")
        else:
            st.info("Enter a task description and click **Generate Agent System**")

st.markdown("---")
st.markdown("""
**How to use the output**  
1. Copy the **System Prompt** into your agent framework (LangGraph, CrewAI, AutoGen, raw OpenAI/Anthropic, etc.)  
2. Use the **Tools** JSON as the tool schema  
3. Implement the memory and error-handling rules in your agent loop  

Built for people who build agents — not just chat prompts.
""")
