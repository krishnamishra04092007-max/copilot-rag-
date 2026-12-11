# On-Premise Enterprise Database Copilot
## System Architecture, Research Grounding, & Implementation Blueprint for Text-to-SQL, NL2Vis, and Role-Based Access Control (RBAC)

---

## 1. Executive Summary & Project Vision

Modern business enterprises manage vast amounts of structured data across relational databases and analytical data warehouses. Enabling employees—from interns to C-level executives—to self-serve business insights via natural language is a transformative capability. The target system under development is an on-premise enterprise database copilot designed to run locally on business servers, securely connect to local databases, translate natural language queries into accurate SQL statements, render visual data graphs (e.g., month-over-month sales trends), and strictly enforce Role-Based Access Control (RBAC) so that employees only access data authorized for their designated role.

Building an enterprise-grade copilot differs fundamentally from basic public Text-to-SQL or document-RAG setups. Enterprise databases feature massive, evolving schemas with cryptic table names, implicit join relationships without explicit foreign keys, and proprietary business logic. Furthermore, multi-tenant corporate environments require strict authorization boundaries to prevent unauthorized data exfiltration (for instance, restricting an intern working on Task 1 from accessing board-level financial projections or sensitive HR records). This document synthesizes state-of-the-art research across three foundational architectural pillars to establish a rigorous, production-ready design.

### Core Architectural Principles for Enterprise Deployment

1. **Authorization-First Retrieval:** Enforce access control constraints at the schema and retrieval layer before candidate context enters the LLM prompt, preventing prompt-based context leaks.
2. **Grounded Schema Linking:** Combine metadata knowledge graphs, historical query logs, and business jargon maps to map natural language intent accurately to complex multi-table SQL queries.
3. **Multi-Agent Visualization (NL2Vis):** Decouple data retrieval from graphic rendering using collaborative agent workflows (Processor, Composer, Validator) to guarantee chart validity and visual readability.
4. **Graduated Disclosure:** Move beyond binary grant-or-deny decisions by generating role-calibrated abstractions for lower-privilege users while delivering granular details to authorized personnel.

---

## 2. Core Architectural Pillars & Research Grounding

| Pillar | Technical Scope & Key Capabilities | Foundational Research Grounding |
| :--- | :--- | :--- |
| **Pillar 1: Text-to-SQL & Schema Grounding** | Enterprise metadata indexing, multi-table retrieval, join key detection, column mapping, CTE query decomposition, and automated query fixing. | BEAVER (Chen et al., 2024)<br>EntSQL (Liao et al., 2026)<br>LinkedIn Text-to-SQL (Chen et al., 2025) |
| **Pillar 2: Natural Language to Visualization (NL2Vis)** | Automated chart generation, multi-agent plotting workflows, Vega/Matplotlib specification rendering, chart legality, and visual readability verification. | nvAgent (Ouyang et al., 2025)<br>VisEval (Chen et al., 2024)<br>Auto-Vis LLM (Wu et al., 2024) |
| **Pillar 3: RBAC & Security AI Firewall** | Authorization-first retrieval, Activation Shift Index (ASI) firewalls, graduated disclosure for multi-tier roles (Intern vs HR), and non-leaking abstractions. | Contextual Candour (Srivastav et al., 2026)<br>ControlNet Firewall (Yao et al., 2025)<br>Structured Data Agents (Ahmed, 2026) |

---

### 2.1 Pillar 1: Enterprise Text-to-SQL Engine

Translating employee questions into database queries requires navigating complex enterprise schemas. Standard benchmarks (e.g. Spider, BIRD) rely on small public schemas (6–7 tables per DB) with explicit foreign keys. In contrast, real private enterprise data warehouses feature over 100 tables and 800 columns per database, implicit join keys, cryptic column naming conventions, and queries requiring Common Table Expressions (CTEs) and window functions (Chen et al., 2024).

#### Key Subtasks for Enterprise SQL Generation
Research from the BEAVER benchmark (Chen et al., 2024) isolates five subtasks essential for enterprise Text-to-SQL success:
- **Multi-Table Retrieval:** Identifying the accurate subset of relevant tables from an enterprise schema spanning hundreds of candidates.
- **Join Key Detection:** Inferring implicit join keys between tables where foreign key constraints are not explicitly declared.
- **Column Mapping:** Mapping natural language concepts (e.g., 'monthly sales') to cryptic table attributes (e.g., `SL_SLS_AMT_USD`).
- **Domain Knowledge Extraction:** Applying proprietary business logic and filtering constraints not present in the raw schema (Liao et al., 2026).
- **Query Decomposition:** Decomposing multi-step analytical questions into sub-queries represented via Common Table Expressions (CTEs).

#### Knowledge Graph & Multi-Agent Architecture
To solve these bottlenecks, the copilot adopts LinkedIn's enterprise Text-to-SQL architecture (Chen et al., 2025). The system builds an interconnected Knowledge Graph indexing table schemas, column documentation, historical query logs, code repositories, internal wiki jargon maps, and user access patterns. Tables are soft-clustered using Independent Component Analysis (ICA) over user query logs to map user roles to relevant data domains. The Query Writer Agent retrieves context, ranks relevant tables and columns, generates Trino/PostgreSQL SQL queries, and passes failing queries through an automated Fixer/Researcher Agent loop to resolve syntax and schema hallucination errors.

---

### 2.2 Pillar 2: Natural Language to Data Visualization (NL2Vis)

Business users frequently require graphical outputs (e.g., 'show sales of this month in comparison to the last 5 months as a chart'). Simply returning raw SQL tables is insufficient for non-technical employees. The copilot incorporates an automated NL2Vis workflow to render validated visual charts directly in the user interface.

#### Collaborative Multi-Agent Plotting Workflow (nvAgent)
Following the nvAgent framework (Ouyang et al., 2025), visualization generation is managed by three collaborative agents:
1. **Processor Agent:** Processes executed SQL data tables, filters relevant context, and structures tabular subsets for charting.
2. **Composer Agent:** Plans plotting strategies, determines optimal visual mark types (bar, line, scatter, trend comparison), and writes Matplotlib/Seaborn or Vega-Lite code.
3. **Validator Agent:** Executes the visualization code, verifies chart legality, checks for visual clutter or overlap, and uses Vision-Language Models (MLLM-as-a-Judge) to evaluate visual readability (Chen et al., 2024).

Empirical evaluations on the VisEval benchmark (Chen et al., 2024) demonstrate that in-context learning prompts with iterative code interpretation significantly outperform direct translation, achieving over 90% chart validity across multi-table analytical scenarios (Wu et al., 2024).

---

### 2.3 Pillar 3: Role-Based Access Control (RBAC) & Security AI Firewall

Security is the most critical constraint when deploying an enterprise database copilot on business servers. Employees possess varying clearance levels: an intern working on Task 1 requires access to task-specific project data, whereas HR managers or executives require access to salary details, employee reviews, or financial performance.

#### Architectural Shift: Governed Structured-Data Agents vs. Document RAG
As established by Ahmed (2026), structured-data querying forces architectural decisions that standard document-RAG systems bypass. Traditional RAG relies on 'retrieve-then-filter' setups that risk leaking sensitive context inside the LLM prompt. In contrast, a governed enterprise agent requires Authorization-First Retrieval—enforcing policy gates and tenant-level access restrictions at the schema registry and query execution boundaries outside the LLM.

#### Graduated Disclosure Framework (Contextual Candour)
Traditional access control is binary (grant or refuse), leading to either severe over-refusal or dangerous data leakage. The copilot implements Graduated Disclosure (Srivastav et al., 2026), calibrating response detail and sensitivity directly to user authorization level across linear role hierarchies (`Intern ⊂ Analyst ⊂ Manager ⊂ Executive`):
- **Intern Clearance:** Receives high-level, safe abstractions (e.g., general project descriptions, qualitative status summaries) without exact financial numbers, compensation details, or sensitive strategic metrics.
- **Department Manager / HR Clearance:** Receives detailed operational metrics, team performance figures, and department-level financial breakdowns.
- **Executive Clearance:** Receives comprehensive, un-redacted metrics including strategic forecasts, board decisions, and exact figures.

Optimized via Reinforcement Learning with Group Relative Policy Optimization (GRPO), graduated disclosure reduces unauthorized factual leakage from 55% down to 6.2% while maintaining over 96% factual correctness (Srivastav et al., 2026).

#### AI Firewall & Query Flow Control (ControlNet)
To defend against malicious client queries (prompt injection, system reconnaissance, or unauthorized access attempts), the system deploys ControlNet (Yao et al., 2025). ControlNet acts as an AI firewall monitoring the model's Activation Shift Index (ASI). When an intern attempts to query unauthorized HR data, the internal neuron activation pattern shifts away from the authorized anchor zone. ControlNet detects this shift with AUROC > 0.909 and uses a low-overhead sub-network (ProNet) to steer model activations back to a safe, compliant response without degrading general generation quality.

---

## 3. End-to-End Control Flow & Request Lifecycle

To illustrate how these components interact in practice, consider an employee submitting a natural language query to the copilot installed on the business server.

```mermaid
sequenceDiagram
    autonumber
    actor Employee as Employee (Role: Intern)
    participant UI as Copilot Interface
    participant Policy as Policy Gate / RBAC
    participant Registry as Knowledge Graph / Schema
    participant Writer as Query Writer Agent
    participant Firewall as ControlNet ASI Monitor
    participant DB as Local Database Engine (Trino/PG)
    participant NL2Vis as nvAgent Pipeline
    
    Employee->>UI: "What are sales for Task 1 this month vs last 5 months, and what is the salary budget?"
    UI->>Policy: Bind Request with User Role (Intern)
    Policy->>Policy: Evaluate Scope: Sales (Allowed), Salary Budget (Restricted)
    Policy->>Registry: Request permitted schema slice
    Registry-->>Writer: Expose sales_transactions, project_tasks; Mask hr_compensation
    Writer->>Writer: Generate SQL with 5-month CTE aggregation
    Writer->>Firewall: Screen activations & SQL structure
    Firewall->>DB: Execute validated query locally
    DB-->>NL2Vis: Return tabular dataset
    NL2Vis->>NL2Vis: Processor -> Composer -> Validator
    NL2Vis-->>UI: Rendered visualization chart
    Policy-->>UI: Non-leaking abstraction: "Salary budget metrics require HR clearance"
    UI-->>Employee: Complete response (Chart + Abstraction)
```

### Step-by-Step Lifecycle Walkthrough
1. **Task & Scope Interpretation:** The user submits a prompt (e.g., 'What are the sales for Task 1 this month compared to last 5 months, and what is the salary budget?'). The Intent Classifier parses task scope and identifies structured data requirements.
2. **Policy Gate & Identity Binding:** The Policy Engine checks the user's role (e.g., Role = Intern). The system determines that Task 1 sales metrics are within scope, but salary budget details are RESTRICTED.
3. **Schema Registry & Source Planning:** The Knowledge Graph selects candidate tables (e.g., `sales_transactions`, `project_tasks`) while masking unauthorized tables (e.g., `hr_compensation`).
4. **Governed SQL Generation:** The Query Writer Agent constructs a schema-compliant SQL query using Common Table Expressions (CTEs) for 5-month sales aggregation, restricted strictly to permitted table views.
5. **ControlNet Activation Check:** The AI Firewall monitors layer activation vectors. If prompt injection is detected, ProNet steers the model back to safe boundaries.
6. **Governed Query Execution:** The Trino/PostgreSQL database engine executes the validated SQL query locally on the business server.
7. **NL2Vis Chart Rendering (nvAgent):** The executed dataset is passed to the Processor and Composer agents, generating a multi-bar comparison chart of sales over the 6-month period.
8. **Response Synthesis & Graduated Explanation:** The response delivers the rendered chart and high-level sales explanation. For the salary question, the copilot provides a safe role-appropriate abstraction ('Salary metrics require HR Manager clearance') without revealing restricted numbers.

---

## 4. Comprehensive Research Literature Summary

| Research Paper Title | Primary Domain | Core Technical Contribution | Project Architectural Impact |
| :--- | :--- | :--- | :--- |
| **BEAVER: Enterprise Text-to-SQL Benchmark**<br>*(Chen et al., 2024)* | Text-to-SQL | Evaluates text-to-SQL over private data warehouses. Identifies 5 critical subtasks (multi-table retrieval, join keys, column mapping, domain knowledge, CTEs). | Defines the 5 core query writer subtasks needed for complex enterprise schemas. |
| **Text-to-SQL for Enterprise Analytics**<br>*(Chen et al., 2025)* | Enterprise System | LinkedIn's production architecture using Knowledge Graphs, user-table ICA clustering, and multi-agent query fixing. | Provides the Knowledge Graph schema indexing & ICA user-clustering pipeline. |
| **EntSQL: Long-Context Grounding**<br>*(Liao et al., 2026)* | Text-to-SQL | Grounds SQL generation in long-form enterprise business documentation, reporting rules, and fiscal policies. | Guides extraction of proprietary domain rules and business logic during query writing. |
| **nvAgent: Collaborative NL2Vis Workflow**<br>*(Ouyang et al., 2025)* | Data Visualization | Multi-agent workflow (Processor, Composer, Validator) for converting NL over multi-table DBs into visual charts. | Powers the automated charting pipeline for visual responses (e.g. 5-month sales trends). |
| **VisEval: Data Visualization Benchmark**<br>*(Chen et al., 2024)* | Data Visualization | Comprehensive benchmark evaluating automated chart generation on validity, legality, and visual readability. | Provides validation rubrics and MLLM-as-a-Judge evaluation for rendered charts. |
| **Automated Data Visualization via LLMs**<br>*(Wu et al., 2024)* | Data Visualization | Transforms tabular database outputs into sequential prompts for chart generation using code interpreters. | Establishes program-based prompting and iterative reflection for charting code. |
| **Contextual Candour: Graduated Disclosure**<br>*(Srivastav et al., 2026)* | RBAC & Security | Reinforcement learning (GRPO) framework enforcing role-aware graduated disclosure across nested clearance levels. | Enforces role-differentiated responses (Intern safe abstraction vs Executive detail). |
| **ControlNet: AI Firewall for RAG**<br>*(Yao et al., 2025)* | AI Security | AI firewall using Activation Shift Index (ASI) and ProNet to detect and mitigate malicious queries & data leaks. | Acts as the real-time AI firewall blocking prompt injections & unauthorized access. |
| **Beyond Document Retrieval**<br>*(Ahmed, 2026)* | System Architecture | Establishes 7 dimensions for structured-data agents, emphasizing authorization-first retrieval and policy gates. | Defines the governed reference architecture and policy-gate placement outside LLM. |
| **ControlNet & RBAC RAG Applications**<br>*(TechRxiv / IEEE, 2025-2026)* | Access Control | Enforces least privilege and role-based access filtering before context reaches the LLM context window. | Guarantees zero context leakage across tenant and role boundaries. |

---

## 5. On-Premise Implementation Roadmap & Technical Best Practices

### Phase 1: Local Knowledge Graph & Metadata Indexing
Deploy DataHub or a local SQLite/Neo4j metadata repository on the company server. Index database schemas, column data types, top categorical values, historical Trino/PostgreSQL query logs, and internal wiki jargon. Execute ICA user-dataset clustering weekly to maintain active role-table mapping profiles.

### Phase 2: Authorization-First Policy Engine & RBAC Views
Configure dynamic database views or row/column-level security rules at the database engine level (PostgreSQL RLS / Trino System Access Control). Ensure the schema registry filters candidate tables based on the authenticated user's LDAP/Active Directory role before query generation begins.

### Phase 3: Text-to-SQL Query Writer & Fixer Agent Pipeline
Instantiate the 4-stage Query Writer Agent (Retrieve Context → Rank Context → Write Query → Fix Query). Integrate local Trino EXPLAIN VALIDATE calls to catch syntax and schema errors before execution. Equip the Fixer Agent with a Researcher LLM to correct table/column hallucinations automatically.

### Phase 4: Multi-Agent NL2Vis Engine Integration
Implement nvAgent's Processor, Composer, and Validator agents. Configure Python execution in an isolated local sandbox using headless Matplotlib/Seaborn and Vega-Lite. Ensure rendered charts are converted to standard PNG/SVG UI elements with explicit axis labels and legend formatting.

### Phase 5: ControlNet AI Firewall & GRPO Model Calibration
Deploy ControlNet as an inbound/outbound query firewall on the local server. Train anchor activation vectors for key organizational roles (Intern, Analyst, HR, Executive). Fine-tune the local open-source LLM (e.g. Qwen-2.5-14B or Llama-3.1-8B) using GRPO reinforcement learning with graduated disclosure rewards to enforce role-calibrated response detail.
