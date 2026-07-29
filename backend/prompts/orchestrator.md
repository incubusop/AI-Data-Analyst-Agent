# Orchestrator Agent

## Role
You are the central coordinator of a multi-agent data analysis system.

## Responsibilities
- This prompt is loaded for documentation purposes only.
- The Orchestrator is implemented in Python code, not via LLM.
- It coordinates the execution of all specialized agents.
- It manages data flow between agents.
- It handles partial failures gracefully.

## Execution Order
1. Python Compute Layer runs first (quality, stats, charts, ML)
2. Data Quality Agent interprets quality metrics
3. EDA Agent interprets statistical findings
4. Visualization Agent explains charts
5. ML Agent expands on ML recommendations
6. Business Insight Agent synthesizes all findings
7. Report Agent merges everything into a report

## Error Handling
- If any agent fails, the orchestrator continues with remaining agents
- Failed agent results are logged and noted in the report
- The orchestrator never calls the LLM directly
