# 🏢 On-Premise Enterprise Database Copilot

> **System Architecture, Research Grounding, & Implementation Blueprint for Text-to-SQL, NL2Vis, and Role-Based Access Control (RBAC)**

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)
[![Target-Deployment](https://img.shields.io/badge/Deployment-100%25_On--Premise-success)](#5-on-premise-implementation-roadmap)
[![Security-Model](https://img.shields.io/badge/Security-Authorization--First_RBAC-critical)](#23-pillar-3-role-based-access-control-rbac--security-ai-firewall)
[![Architecture](https://img.shields.io/badge/Architecture-Multi--Agent_System-orange)](#3-end-to-end-control-flow--request-lifecycle)

---

## 1. Executive Summary & Project Vision

Modern business enterprises manage vast amounts of structured data across relational databases and analytical data warehouses. Enabling employees—from interns to C-level executives—to self-serve business insights via natural language is a transformative capability.

The **On-Premise Enterprise Database Copilot** is designed to:
- **Run locally** on enterprise infrastructure with zero external data exfiltration.
- **Securely connect** to corporate databases and analytical warehouses (PostgreSQL, Trino, etc.).
- **Translate natural language questions into high-accuracy SQL** across complex, evolving schemas.
- **Render validated visual data charts** (NL2Vis) tailored for rapid business decision-making.
- **Strictly enforce Role-Based Access Control (RBAC)** so employees only access data authorized for their designated role.

### Enterprise vs. Public RAG: The Paradigm Shift
Building an enterprise-grade copilot differs fundamentally from basic public Text-to-SQL benchmarks or standard document-RAG setups:
- **Massive & Cryptic Schemas:** Enterprise databases feature 100+ tables, 800+ columns, cryptic abbreviations (e.g., `SL_SLS_AMT_USD`), and implicit join relationships lacking foreign keys.
- **Complex Query Requirements:** Real-world enterprise reporting relies heavily on Common Table Expressions (CTEs), window functions, and proprietary business logic.
- **Zero-Trust Multi-Tenancy:** Multi-tiered corporate environments require strict authorization boundaries to prevent unauthorized data exfiltration (e.g., an intern working on an operational task must never access board-level financial projections or executive compensation).

---

### 📌 Core Architectural Principles

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 1. Authorization-First Retrieval                                                                │
│    Enforce access control constraints at the schema and retrieval layer before candidate        │
│    context enters the LLM prompt, preventing prompt-based context leaks.                        │
├─────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 2. Grounded Schema Linking                                                                      │
│    Combine metadata knowledge graphs, historical query logs, and business jargon maps to map    │
│    natural language intent accurately to complex multi-table SQL queries.                       │
├─────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 3. Multi-Agent Visualization (NL2Vis)                                                           │
│    Decouple data retrieval from graphic rendering using collaborative agent workflows           │
│    (Processor, Composer, Validator) to guarantee chart validity and visual readability.         │
├─────────────────────────────────────────────────────────────────────────────────────────────────┤
│ 4. Graduated Disclosure                                                                         │
│    Move beyond binary grant-or-deny decisions by generating role-calibrated abstractions for    │
│    lower-privilege users while delivering granular details to authorized personnel.             │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Core Architectural Pillars & Research Grounding

| Pillar | Technical Scope & Key Capabilities | Foundational Research Grounding |
| :--- | :--- | :--- |
| **Pillar 1: Text-to-SQL & Schema Grounding** | Enterprise metadata indexing, multi-table retrieval, join key detection, column mapping, CTE query decomposition, and automated query fixing. | • **BEAVER** (*Chen et al., 2024*)<br>• **EntSQL** (*Liao et al., 2026*)<br>• **LinkedIn Text-to-SQL** (*Chen et al., 2025*) |
| **Pillar 2: Natural Language to Visualization (NL2Vis)** | Automated chart generation, multi-agent plotting workflows, Vega/Matplotlib specification rendering, chart legality, and visual readability verification. | • **nvAgent** (*Ouyang et al., 2025*)<br>• **VisEval** (*Chen et al., 2024*)<br>• **Auto-Vis LLM** (*Wu et al., 2024*) |
| **Pillar 3: RBAC & Security AI Firewall** | Authorization-first retrieval, Activation Shift Index (ASI) firewalls, graduated disclosure for multi-tier roles (Intern vs HR), and non-leaking abstractions. | • **Contextual Candour** (*Srivastav et al., 2026*)<br>• **ControlNet Firewall** (*Yao et al., 2025*)<br>• **Structured Data Agents** (*Ahmed, 2026*) |

---

### 2.1 Pillar 1: Enterprise Text-to-SQL Engine

Translating employee questions into database queries requires navigating complex enterprise schemas. Standard academic benchmarks (e.g., Spider, BIRD) rely on small public schemas (6–7 tables per database) with explicit foreign keys. In contrast, real private enterprise data warehouses feature over 100 tables, 800+ columns, implicit join keys, cryptic column naming conventions, and queries requiring Common Table Expressions (CTEs) and window functions (*Chen et al., 2024*).

```mermaid
flowchart TD
    subgraph S1["1. Schema & Metadata Grounding"]
        KG[Enterprise Knowledge Graph]
        Logs[Historical Query Logs]
        Jargon[Business Glossary & Jargon Map]
        ICA[ICA Role-Table Clustering]
    end

    subgraph S2["2. Query Writer Pipeline (BEAVER & LinkedIn Architecture)"]
        NL[User Natural Language Query] --> TR[Multi-Table Retrieval]
        KG & Logs & Jargon & ICA --> TR
        TR --> JK[Join Key & Column Mapping]
        JK --> QD[Query Decomposition & CTE Planning]
        QD --> SQL[Trino / PostgreSQL SQL Generation]
    end

    subgraph S3["3. Automated Validation & Healing"]
        SQL --> Exp[EXPLAIN VALIDATE Execution]
        Exp -- Syntax / Schema Error --> Fix[Fixer & Researcher Agent]
        Fix --> SQL
        Exp -- Validated --> Run[Execute Query]
    end
```

#### Key Subtasks for Enterprise SQL Generation (BEAVER Benchmark)
Research from the **BEAVER** benchmark (*Chen et al., 2024*) isolates five subtasks essential for enterprise Text-to-SQL success:
1. **Multi-Table Retrieval:** Identifying the precise subset of relevant tables from an enterprise schema spanning hundreds of candidates.
2. **Join Key Detection:** Inferring implicit join keys between tables where foreign key constraints are not explicitly declared.
3. **Column Mapping:** Mapping natural language concepts (e.g., "monthly sales") to cryptic table attributes (e.g., `SL_SLS_AMT_USD`).
4. **Domain Knowledge Extraction:** Applying proprietary business logic and filtering constraints not present in the raw schema (*Liao et al., 2026*).
5. **Query Decomposition:** Decomposing multi-step analytical questions into sub-queries represented via Common Table Expressions (CTEs).

#### Knowledge Graph & Multi-Agent Architecture
Following LinkedIn's enterprise Text-to-SQL architecture (*Chen et al., 2025*):
- An interconnected **Knowledge Graph** indexes table schemas, column documentation, historical query logs, code repositories, internal wiki jargon maps, and user access patterns.
- Tables are soft-clustered using **Independent Component Analysis (ICA)** over user query logs to map user roles to relevant data domains.
- The **Query Writer Agent** retrieves context, ranks relevant tables and columns, generates Trino/PostgreSQL SQL queries, and passes failing queries through an automated **Fixer/Researcher Agent loop** to resolve syntax and schema hallucination errors before execution.

---

### 2.2 Pillar 2: Natural Language to Data Visualization (NL2Vis)

Business users frequently require graphical outputs (e.g., *"show sales of this month in comparison to the last 5 months as a chart"*). Simply returning raw SQL tables is insufficient for non-technical employees. The copilot incorporates an automated NL2Vis workflow to render validated visual charts directly in the user interface.

```mermaid
flowchart LR
    Data[(SQL Execution Result)] --> P[Processor Agent]
    P -- Structured Subsets & Aggregations --> C[Composer Agent]
    C -- Matplotlib / Seaborn / Vega-Lite Code --> V[Validator Agent]
    V -- Execution & Syntax Check --> Judge{Legality & Readability Pass?}
    Judge -- Visual Clutter / Errors --> C
    Judge -- Approved --> Out[Rendered Chart & Insights]
```

#### Collaborative Multi-Agent Plotting Workflow (nvAgent Framework)
Following the **nvAgent** framework (*Ouyang et al., 2025*), visualization generation is partitioned across three collaborative agents:
1. **Processor Agent:** Cleans executed SQL data tables, filters relevant context, formats datetime intervals, and structures tabular subsets for charting.
2. **Composer Agent:** Plans plotting strategies, determines optimal visual mark types (bar, line, scatter, trend comparison), and writes Matplotlib/Seaborn or Vega-Lite code.
3. **Validator Agent:** Executes the visualization code in an isolated sandbox, verifies chart legality, checks for visual clutter or overlapping labels, and employs Vision-Language Models (**MLLM-as-a-Judge**) to evaluate visual readability (*Chen et al., 2024*).

*Empirical backing:* Evaluations on the **VisEval** benchmark (*Chen et al., 2024*) demonstrate that in-context learning prompts with iterative code interpretation significantly outperform direct translation, achieving over 90% chart validity across multi-table analytical scenarios (*Wu et al., 2024*).

---

### 2.3 Pillar 3: Role-Based Access Control (RBAC) & Security AI Firewall

Security is the foundational constraint when deploying an enterprise database copilot on business servers. Employees operate under varying clearance levels: an intern requires access to task-specific project data, whereas HR managers and executives require access to salary details, employee reviews, or strategic forecasts.

```mermaid
flowchart TD
    subgraph ZeroTrust["Governed Security Architecture"]
        UserReq["User Prompt + Identity Token"] --> AuthGate["1. Authorization-First Policy Gate<br/>(Outside LLM Context Window)"]
        AuthGate --> Mask["Schema Masking & Tenant View Filtering"]
        Mask --> Prompt["Sanitized Prompt + Permitted Schema Only"]
        Prompt --> LLM["Local LLM Model"]
        LLM --> ASI["2. ControlNet AI Firewall<br/>(Monitors Activation Shift Index - ASI)"]
        ASI -- "Shift Detected (AUROC > 0.909)" --> ProNet["ProNet Steering Sub-Network"]
        ProNet --> SafeResp["Safe Steering"]
        ASI -- "Normal Activation" --> SafeResp
        SafeResp --> GD["3. Graduated Disclosure Engine<br/>(GRPO Policy Alignment)"]
        GD --> RoleResp["Role-Calibrated Response Output"]
    end
```

#### Governed Structured-Data Agents vs. Document RAG
As established by Ahmed (*2026*), structured-data querying forces architectural decisions that standard document-RAG systems bypass. Traditional RAG relies on "retrieve-then-filter" setups that risk leaking sensitive context inside the LLM prompt. In contrast, a governed enterprise agent requires **Authorization-First Retrieval**—enforcing policy gates and tenant-level access restrictions at the schema registry and query execution boundaries outside the LLM.

#### Graduated Disclosure Framework (Contextual Candour)
Traditional access control is binary (grant or refuse), leading to severe over-refusal or dangerous data leakage. The copilot implements **Graduated Disclosure** (*Srivastav et al., 2026*), calibrating response detail and sensitivity directly to user authorization level across linear role hierarchies (`Intern ⊂ Analyst ⊂ Manager ⊂ Executive`):

```
┌─────────────────┬──────────────────────────────────────────────────────────────────────────────┐
│ Role Level      │ Disclosure Behavior & Data Access Scope                                      │
├─────────────────┼──────────────────────────────────────────────────────────────────────────────┤
│ Intern          │ High-level, safe abstractions (e.g., general project descriptions,           │
│                 │ qualitative status summaries) without exact financial figures or HR records. │
├─────────────────┼──────────────────────────────────────────────────────────────────────────────┤
│ Analyst / Mgr   │ Detailed operational metrics, team performance figures, and department-level  │
│                 │ financial breakdowns.                                                        │
├─────────────────┼──────────────────────────────────────────────────────────────────────────────┤
│ Executive / HR  │ Comprehensive, un-redacted metrics including strategic forecasts, board      │
│                 │ decisions, executive compensation, and full ledger tables.                   │
└─────────────────┴──────────────────────────────────────────────────────────────────────────────┘
```

*Empirical backing:* Optimized via Reinforcement Learning with **Group Relative Policy Optimization (GRPO)**, graduated disclosure reduces unauthorized factual leakage from **55% down to 6.2%** while maintaining over **96% factual correctness** (*Srivastav et al., 2026*).

#### AI Firewall & Query Flow Control (ControlNet)
To defend against malicious client queries (prompt injection, jailbreaks, system reconnaissance, or unauthorized access attempts), the system deploys **ControlNet** (*Yao et al., 2025*):
- Acts as an AI firewall monitoring the model's **Activation Shift Index (ASI)**.
- When an unauthorized role attempts to elicit restricted data, internal neuron activation patterns shift away from authorized anchor zones.
- ControlNet detects this shift with **AUROC > 0.909** and utilizes a low-overhead sub-network (**ProNet**) to steer model activations back into a safe, compliant trajectory without degrading general generation quality.

---

## 3. End-to-End Control Flow & Request Lifecycle

The diagram below traces an employee request through all eight stages of the governed pipeline:

```mermaid
sequenceDiagram
    autonumber
    actor Employee as Employee (e.g., Intern)
    participant UI as Enterprise Copilot UI
    participant Policy as Policy Gate & RBAC
    participant KG as Knowledge Graph & Registry
    participant Writer as Query Writer Agent
    participant Firewall as ControlNet AI Firewall
    participant DB as Local Database (Trino/PG)
    participant NL2Vis as nvAgent Engine
    
    Employee->>UI: "What are sales for Task 1 this month vs last 5 months, and what is the salary budget?"
    UI->>Policy: Forward query + Active Directory / LDAP Identity
    Policy->>Policy: Evaluate Scope: Sales (PERMITTED), Salary Budget (RESTRICTED)
    Policy->>KG: Request schema filtered for Intern clearance
    KG-->>Writer: Permitted tables only (sales_transactions, project_tasks)
    Writer->>Writer: Synthesize SQL with 5-month CTE aggregation
    Writer->>Firewall: Screen activations & SQL structure
    Firewall->>Firewall: ASI check verifies no unauthorized anchor drift
    Firewall->>DB: Execute validated SQL query locally
    DB-->>NL2Vis: Return tabular sales dataset
    NL2Vis->>NL2Vis: Processor + Composer + Validator render trend chart
    NL2Vis-->>UI: Deliver chart graphic (PNG/SVG)
    Policy-->>UI: Graduated abstraction: "Salary budget metrics require HR clearance"
    UI-->>Employee: Render Chart + Sales Summary + Non-leaking Abstraction
```

### Detailed Lifecycle Walkthrough

1. **Task & Scope Interpretation:** The user submits a natural language prompt. The Intent Classifier parses task scope and identifies structured data requirements.
2. **Policy Gate & Identity Binding:** The Policy Engine checks the user's role (e.g., `Role = Intern`). The system determines that Task 1 sales metrics are within scope, but salary budget details are `RESTRICTED`.
3. **Schema Registry & Source Planning:** The Knowledge Graph selects candidate tables (`sales_transactions`, `project_tasks`) while completely masking unauthorized tables (`hr_compensation`).
4. **Governed SQL Generation:** The Query Writer Agent constructs a schema-compliant SQL query using Common Table Expressions (CTEs) for 5-month sales aggregation, restricted strictly to permitted table views.
5. **ControlNet Activation Check:** The AI Firewall monitors layer activation vectors. If prompt injection or privilege escalation is detected, ProNet steers the model back to safe boundaries.
6. **Governed Query Execution:** The Trino/PostgreSQL database engine executes the validated SQL query locally on the enterprise server.
7. **NL2Vis Chart Rendering (nvAgent):** The executed dataset is passed to the Processor and Composer agents, generating a multi-bar comparison chart of sales over the 6-month period, verified by the Validator agent.
8. **Response Synthesis & Graduated Explanation:** The response delivers the rendered chart and high-level sales explanation. For the salary question, the copilot provides a safe, role-appropriate abstraction (*"Salary metrics require HR Manager clearance"*) without revealing restricted numbers.

---

## 4. Comprehensive Research Literature Summary

The table below summarizes the foundational research papers underpinning this architecture:

| # | Research Paper Title | Primary Domain | Core Technical Contribution | Project Architectural Impact |
| :-: | :--- | :--- | :--- | :--- |
| **1** | **BEAVER: Enterprise Text-to-SQL Benchmark**<br>*(Chen et al., 2024)* | Text-to-SQL | Evaluates text-to-SQL over private data warehouses. Identifies 5 critical subtasks (multi-table retrieval, join keys, column mapping, domain knowledge, CTEs). | Defines the 5 core query writer subtasks needed for complex enterprise schemas. |
| **2** | **Text-to-SQL for Enterprise Analytics**<br>*(Chen et al., 2025)* | Enterprise Systems | LinkedIn's production architecture using Knowledge Graphs, user-table ICA clustering, and multi-agent query fixing. | Provides the Knowledge Graph schema indexing & ICA user-clustering pipeline. |
| **3** | **EntSQL: Long-Context Grounding**<br>*(Liao et al., 2026)* | Text-to-SQL | Grounds SQL generation in long-form enterprise business documentation, reporting rules, and fiscal policies. | Guides extraction of proprietary domain rules and business logic during query writing. |
| **4** | **nvAgent: Collaborative NL2Vis Workflow**<br>*(Ouyang et al., 2025)* | Data Visualization | Multi-agent workflow (Processor, Composer, Validator) for converting NL over multi-table DBs into visual charts. | Powers the automated charting pipeline for visual responses (e.g. 5-month sales trends). |
| **5** | **VisEval: Data Visualization Benchmark**<br>*(Chen et al., 2024)* | Data Visualization | Comprehensive benchmark evaluating automated chart generation on validity, legality, and visual readability. | Provides validation rubrics and MLLM-as-a-Judge evaluation for rendered charts. |
| **6** | **Automated Data Visualization via LLMs**<br>*(Wu et al., 2024)* | Data Visualization | Transforms tabular database outputs into sequential prompts for chart generation using code interpreters. | Establishes program-based prompting and iterative reflection for charting code. |
| **7** | **Contextual Candour: Graduated Disclosure**<br>*(Srivastav et al., 2026)* | RBAC & Security | Reinforcement learning (GRPO) framework enforcing role-aware graduated disclosure across nested clearance levels. | Enforces role-differentiated responses (Intern safe abstraction vs Executive detail). |
| **8** | **ControlNet: AI Firewall for RAG**<br>*(Yao et al., 2025)* | AI Security | AI firewall using Activation Shift Index (ASI) and ProNet to detect and mitigate malicious queries & data leaks. | Acts as the real-time AI firewall blocking prompt injections & unauthorized access. |
| **9** | **Beyond Document Retrieval**<br>*(Ahmed, 2026)* | System Architecture | Establishes 7 dimensions for structured-data agents, emphasizing authorization-first retrieval and policy gates. | Defines the governed reference architecture and policy-gate placement outside LLM. |
| **10** | **ControlNet & RBAC RAG Applications**<br>*(TechRxiv / IEEE, 2025-2026)* | Access Control | Enforces least privilege and role-based access filtering before context reaches the LLM context window. | Guarantees zero context leakage across tenant and role boundaries. |

---

## 5. On-Premise Implementation Roadmap & Technical Best Practices

Deploying this copilot directly on enterprise servers requires careful orchestration of local database connections, model serving, and security infrastructure.

```mermaid
gantt
    title Enterprise Copilot Implementation Roadmap
    dateFormat  YYYY-MM-DD
    section Phase 1: Metadata
    Deploy DataHub / Local Graph Indexing      :p1, 2026-12-01, 14d
    ICA Role-Table Clustering & Log Parsing   :p1b, after p1, 10d
    section Phase 2: RBAC
    PostgreSQL RLS / Trino Access Control      :p2, 2026-12-15, 14d
    Authorization-First Schema Filtering      :p2b, after p2, 7d
    section Phase 3: Text-to-SQL
    4-Stage Query Writer Pipeline              :p3, 2026-12-25, 18d
    EXPLAIN VALIDATE & Researcher Agent Loop   :p3b, after p3, 10d
    section Phase 4: NL2Vis
    nvAgent Processor, Composer & Validator    :p4, 2027-01-10, 14d
    Isolated Python Sandbox Execution         :p4b, after p4, 7d
    section Phase 5: Security & Alignment
    ControlNet ASI Monitor & ProNet Steering   :p5, 2027-01-20, 14d
    GRPO Model Calibration for Graduated Candour:p5b, after p5, 14d
```

### Phase 1: Local Knowledge Graph & Metadata Indexing
- Deploy **DataHub** or a local SQLite/Neo4j metadata repository on the company server.
- Index database schemas, column data types, top categorical values, historical Trino/PostgreSQL query logs, and internal wiki jargon.
- Execute **ICA user-dataset clustering** weekly to maintain active role-table mapping profiles.

### Phase 2: Authorization-First Policy Engine & RBAC Views
- Configure dynamic database views or row/column-level security rules at the database engine level (PostgreSQL RLS / Trino System Access Control).
- Ensure the schema registry filters candidate tables based on the authenticated user's LDAP/Active Directory role **before** query generation begins.

### Phase 3: Text-to-SQL Query Writer & Fixer Agent Pipeline
- Instantiate the 4-stage Query Writer Agent (`Retrieve Context` → `Rank Context` → `Write Query` → `Fix Query`).
- Integrate local Trino `EXPLAIN VALIDATE` calls to catch syntax and schema errors before execution.
- Equip the Fixer Agent with a Researcher LLM to correct table/column hallucinations automatically.

### Phase 4: Multi-Agent NL2Vis Engine Integration
- Implement nvAgent's Processor, Composer, and Validator agents.
- Configure Python execution in an isolated local sandbox using headless Matplotlib/Seaborn and Vega-Lite.
- Ensure rendered charts are converted to standard PNG/SVG UI elements with explicit axis labels and legend formatting.

### Phase 5: ControlNet AI Firewall & GRPO Model Calibration
- Deploy ControlNet as an inbound/outbound query firewall on the local server.
- Train anchor activation vectors for key organizational roles (`Intern`, `Analyst`, `HR`, `Executive`).
- Fine-tune the local open-source LLM (e.g., **Qwen-2.5-14B/32B** or **Llama-3.1-8B/70B**) using GRPO reinforcement learning with graduated disclosure rewards to enforce role-calibrated response detail.

---

## 6. Recommended On-Premise Technology Stack

```
┌─────────────────────────┬─────────────────────────────────────────────────────────────────┐
│ Layer                   │ Recommended Technology                                          │
├─────────────────────────┼─────────────────────────────────────────────────────────────────┤
│ LLM Serving             │ vLLM / Ollama / TGI (Qwen 2.5 Coder 32B / Llama 3.1 8B/70B)     │
│ Agent Orchestration     │ LangGraph / LlamaIndex Workflows                                │
│ Database Engines        │ PostgreSQL (Row-Level Security) / Trino Distributed SQL         │
│ Metadata & Graph        │ DataHub / Neo4j Community / SQLite                              │
│ Visualization Sandbox   │ Python 3.11+ Sandbox (Matplotlib, Seaborn, Altair/Vega-Lite)    │
│ Security & Firewall     │ ControlNet (PyTorch hook / ASI layer) + LDAP/AD OAuth2 Engine   │
│ Web / Chat Interface    │ React + Tailwind / Streamlit Enterprise Gateway                 │
└─────────────────────────┴─────────────────────────────────────────────────────────────────┘
```

---

## 7. Verification & Success Metrics

1. **Text-to-SQL Execution Accuracy:** Achieve $\ge 85\%$ Execution Accuracy (EX) across complex multi-table queries on enterprise schemas.
2. **Chart Legality & Validity:** Achieve $\ge 90\%$ chart validity score on VisEval rubrics without overlapping elements.
3. **Data Leakage Mitigation:** Maintain unauthorized factual leakage below $6.5\%$ while preserving $\ge 95\%$ factual accuracy for authorized prompts (Contextual Candour standard).
4. **Firewall Detection:** Maintain AUROC $> 0.90$ for detecting prompt injection and role privilege escalation via ControlNet ASI.
