# DukaanIQ AI

### Your Shop. Your Numbers. Your Intelligence.

**An intelligent digital ledger and shop-management platform built for small businesses in Pakistan.**

<img width="650" height="362" alt="Screenshot (2671)" src="https://github.com/user-attachments/assets/e1b35c53-69a4-455f-bbd2-6eff998c7560" />

DukaanIQ AI helps shopkeepers manage daily sales, inventory, customers, udhaar (credit), repayments, expenses, and business performance from one workspace.

Shopkeepers can describe transactions in **Roman Urdu or English** instead of filling out complicated forms. The assistant extracts available transaction information, presents an editable preview, and saves it only after user confirmation.

Built for **National Hackathon 2026 — AWS Student Builder Group COMSATS Sahiwal × ILC × Devsinc.**

<!-- Technology badges -->
<p>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-Backend-3776AB?logo=python&logoColor=white" alt="Python"></a>
  <a href="https://fastapi.tiangolo.com/"><img src="https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white" alt="FastAPI"></a>
  <a href="https://react.dev/"><img src="https://img.shields.io/badge/React-Frontend-61DAFB?logo=react&logoColor=black" alt="React"></a>
  <a href="https://www.typescriptlang.org/"><img src="https://img.shields.io/badge/TypeScript-Frontend-3178C6?logo=typescript&logoColor=white" alt="TypeScript"></a>
  <a href="https://www.sqlite.org/"><img src="https://img.shields.io/badge/SQLite-Local_Database-003B57?logo=sqlite&logoColor=white" alt="SQLite"></a>
  <a href="https://www.postgresql.org/"><img src="https://img.shields.io/badge/PostgreSQL-Production_Database-4169E1?logo=postgresql&logoColor=white" alt="PostgreSQL"></a>
  <a href="https://vercel.com/"><img src="https://img.shields.io/badge/Hosting-Vercel-black?logo=vercel&logoColor=white" alt="Vercel"></a>
  <a href="https://neon.com/"><img src="https://img.shields.io/badge/Database-Neon-00E599?logo=neon&logoColor=black" alt="Neon"></a>
</p>

<p>
  <a href="https://dukaandiq-web.vercel.app/">Try DukaanIQ AI</a> ·
  <a href="https://github.com/codewithsami1234/DukaanIQ-AI">GitHub Repository</a> ·
  <a href="https://dukaaniq-api-live.vercel.app/api/health">API Health</a> ·
  <a href="#local-installation">Run Locally</a>
</p>

Youtube link:https://youtu.be/23nwrdLAuAs?si=rItgxMOICZOOkj5E

---

## Table of Contents

- [Overview](#overview)
- [The Problem](#the-problem)
- [Our Solution](#our-solution)
- [Key Features](#key-features)
- [How It Works](#how-it-works)
- [AI Transaction Assistant](#ai-transaction-assistant)
- [Financial Logic](#financial-logic)
- [Technology Stack](#technology-stack)
- [System Architecture](#system-architecture)
- [Project Structure](#project-structure)
- [Requirements](#requirements)
- [Local Installation](#local-installation)
- [Environment Configuration](#environment-configuration)
- [Production Deployment](#production-deployment)
- [Testing](#testing)
- [Security and Privacy](#security-and-privacy)
- [Current Limitations](#current-limitations)
- [Documentation](#documentation)
- [Contributing](#contributing)
- [License](#license)

---

## Overview

Small shops are an important part of Pakistan's economy, but many shopkeepers still manage their daily business using notebooks, calculators, and manual records.

Tracking sales, inventory, customer credit, repayments, and expenses separately can make it difficult to understand the actual financial position of a shop.

DukaanIQ AI brings these operations into one digital workspace.

Shop owners can:

- Maintain product and inventory records.
- Record cash and credit sales.
- Manage customer information.
- Track outstanding udhaar.
- Record customer repayments.
- Record business expenses.
- Monitor business performance.
- Understand financial figures through business insights.
- Enter transactions using natural Roman Urdu or English.

The objective is to make digital business management accessible, practical, and understandable for everyday shopkeepers.

## The Problem

Traditional small-business record keeping creates several challenges:

1. **Manual transaction entry:** Recording every sale and purchase takes time.
2. **Inventory confusion:** Shopkeepers may struggle to track available stock and purchases.
3. **Unmanaged customer credit:** Outstanding udhaar and repayments can become difficult to monitor.
4. **Unclear profitability:** Sales revenue alone does not show actual estimated profit.
5. **Disconnected records:** Products, customers, expenses, and sales are often maintained separately.
6. **Language barriers:** Many shopkeepers are more comfortable describing transactions in Roman Urdu than using complicated accounting interfaces.

## Our Solution

DukaanIQ AI provides an integrated shop-management workspace with a natural-language transaction assistant.

The platform combines:

- A digital business ledger.
- Product and inventory management.
- Customer and udhaar tracking.
- Transaction management.
- Expense records.
- Financial reporting.
- Database-backed business insights.
- A local rule-based transaction parser.

**Core principle: Business figures should come from stored transaction records, not invented AI-generated numbers.**

---

## Key Features

### 1. Shop and Account Management

Manage access to the shop-management workspace through the application's authentication and account workflows.

### 2. Product and Inventory Management

Maintain product information and track stock changes through business transactions.

Inventory-related workflows include:

- Product records.
- Purchase transactions.
- Stock updates.
- Product cost tracking.
- Inventory visibility.

### 3. Sales and Transaction Management

Record everyday business transactions.

Supported transaction workflows include:

- Cash sales.
- Credit sales.
- Transaction history.
- Transaction details.
- Editable transaction previews.
- Confirmation before saving.

A transaction is not saved merely because the assistant extracts information from a message. The user reviews and confirms it first.

### 4. Customer Management

Maintain customer records and associate credit transactions and repayments with the relevant customers.

This helps shopkeepers understand customer balances and outstanding amounts.

### 5. Udhaar and Repayment Tracking

Manage customer credit without incorrectly counting repayments as new sales.

The system supports:

- Credit given to customers.
- Outstanding balances.
- Repayment records.
- Partial repayments.
- Balance validation.

### 6. Expense Management

Record operating expenses such as electricity bills and other shop-related costs.

These expenses contribute to estimated profit calculations.

### 7. AI Transaction Assistant

Describe business transactions in everyday language.

Examples include:

- Product sales.
- Customer credit.
- Shop expenses.
- Inventory purchases.

The local parser extracts available information and requests clarification when required details are missing.

### 8. Business Insights

Understand shop performance using figures calculated from stored business records.

The assistant explains database-derived results rather than independently inventing financial figures.

### 9. Reports

Generate business reports using the application's implemented reporting functionality.

Reports are based on stored application data and existing reporting calculations.

---

## How It Works

The general transaction workflow is:

1. The shop owner signs in.
2. The owner manages products and customer records.
3. The owner describes a transaction in Roman Urdu or English.
4. The local parser identifies available transaction information.
5. The application requests missing details when necessary.
6. The user reviews and edits the transaction preview.
7. The transaction is saved after confirmation.
8. Relevant business records are updated.
9. Dashboard figures and reports reflect stored records.
10. Business Insights explain the resulting financial information.

This workflow keeps the user in control of important financial records.

---

## AI Transaction Assistant

DukaanIQ AI uses a local rule-based transaction parser by default.

It is designed to understand practical shop-related language in Roman Urdu and English.

### Example 1: Multiple Product Sales

Input:

`Aaj 5 kilo cheeni 750 rupay ki biki aur 2 oil bottles 1200 rupay ki biki.`

The assistant attempts to identify products, quantities, and amounts from the message.

### Example 2: Customer Credit

Input:

`Ali ne 2000 rupay udhaar liye.`

The assistant identifies the customer-credit transaction.

### Example 3: Shop Expense

Input:

`Shop ka bijli bill 3500 rupay pay kiya.`

The assistant identifies the expense information.

### Example 4: Inventory Purchase

Input:

`20 oil bottles 9000 rupay mein purchase ki.`

The assistant identifies the inventory purchase information.

### Grounding and Validation

The transaction assistant follows important safeguards:

- It does not intentionally invent missing quantities or amounts.
- It asks for clarification when required information is missing.
- Extracted information is presented for user review.
- The user confirms the transaction before it is saved.
- Business Insights use figures calculated from stored business records.

### Optional External Parser

The application can be configured to use another compatible parser provider.

This is optional. The default transaction parser does not require a paid AI API.

External provider configuration uses:

- `AI_PROVIDER`
- `AI_PROVIDER_URL`
- `AI_PROVIDER_API_KEY`

External responses are subject to extraction validation and local fallback behavior.

---

## Financial Logic

Financial accuracy is important for a shop-management application.

DukaanIQ AI follows explicit accounting rules for transaction calculations.

### Amount and Quantity Representation

- Money amounts are stored as integer paisa.
- Rs 1 = 100 paisa.
- Quantities are stored as integer thousandths of a unit.

Using integer representations helps avoid common floating-point precision problems in financial calculations.

### Estimated Profit

**Estimated Profit = Sales Revenue − Cost of Goods Sold − Operating Expenses**

### Sales

Both cash sales and credit sales count as sales.

Giving goods to a customer on udhaar does not mean that the sale should be ignored.

### Cost of Goods Sold

The product's purchase cost is recorded at the time of sale.

This preserves the cost information associated with the sold item.

### Inventory Purchases

Inventory purchases increase available stock.

They are not subtracted again as operating expenses on top of the cost of goods sold.

### Customer Credit

Customer credit and repayments change customer balances.

They are not treated as new sales.

### Outstanding Udhaar

**Outstanding Udhaar = Credit Given − Repayments**

Partial repayments are supported and cannot exceed the remaining open balance.

These rules help prevent double counting and misleading business summaries.

---

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React |
| Frontend Language | TypeScript |
| Frontend Build Tool | Vite |
| Backend | Python |
| Backend Framework | FastAPI |
| Local Database | SQLite |
| Production Database | Neon PostgreSQL |
| Production Hosting | Vercel |
| Transaction Understanding | Local rule-based parser |
| API Communication | HTTP / REST |
| Backend Testing | Pytest |
| Frontend Testing | Vitest |
| Frontend Build | Vite |

---

## System Architecture

DukaanIQ AI separates its frontend, backend, business logic, and database responsibilities.

### Frontend

The React frontend provides the shop-management interface.

Responsibilities include:

- User interaction.
- Authentication workflows.
- Product and customer management.
- Transaction entry and review.
- Dashboard presentation.
- Business reporting.
- Communication with the backend API.

### Backend

The FastAPI backend handles application logic and data operations.

Responsibilities include:

- API endpoints.
- Request validation.
- Authentication and authorization workflows.
- Transaction processing.
- Product and customer operations.
- Financial calculations.
- Business services.
- Reporting and data access.

### Database

The application uses different databases for local development and production.

**Local development:** SQLite.

**Production:** Existing Neon PostgreSQL branch.

### AI Processing

The default transaction parser processes supported Roman Urdu and English transaction descriptions using local rule-based logic.

An optional external parser can be configured, but it is not required for the default workflow.

### Architecture Flow

```text
                  Shop Owner
                       |
                       v
               React Frontend
                       |
                   REST API
                       |
                       v
                FastAPI Backend
                       |
           +-----------+-----------+
           |           |           |
           v           v           v
        Business   Transaction  Validation
        Services     Parser      and Rules
           |           |           |
           +-----------+-----------+
                       |
                       v
                   Database
                       |
              +--------+--------+
              |                 |
              v                 v
           SQLite           PostgreSQL
         Development        Production
```

---

## Project Structure

The repository is organized into backend, frontend, documentation, and deployment-related files.

```text
DukaanIQ-AI/
│
├── backend/
│   ├── app/
│   │   ├── ai/
│   │   ├── api/
│   │   │   └── routes/
│   │   ├── core/
│   │   ├── db/
│   │   ├── fonts/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   │
│   ├── tests/
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── Dockerfile
│   └── vercel.json
│
├── frontend/
│   ├── src/
│   │   ├── hooks/
│   │   ├── pages/
│   │   ├── services/
│   │   └── test/
│   │
│   ├── package.json
│   └── .env.example
│
├── docs/
│   ├── architecture.md
│   ├── deployment.md
│   └── MANUAL_DEPLOYMENT_GUIDE.md
│
├── scripts/
│   ├── check-deployment.ps1
│   ├── deploy-backend.ps1
│   └── deploy-frontend.ps1
│
├── .env.example
├── .gitignore
├── README.md
├── package.json
└── package-lock.json
```

---

## Requirements

For local development, install:

- Python compatible with the backend dependencies.
- Node.js compatible with the frontend package configuration.
- npm.
- Git.
- Windows PowerShell or Command Prompt.

Check the project configuration files for exact supported runtime versions.

---

## Local Installation

### 1. Clone the Repository

```cmd
git clone https://github.com/codewithsami1234/DukaanIQ-AI.git
```

Move into the project:

```cmd
cd DukaanIQ-AI
```

### 2. Configure the Backend

Open a terminal from the project root:

```cmd
cd backend
```

Create a virtual environment:

```cmd
py -m venv .venv
```

Install dependencies:

```cmd
.\.venv\Scripts\python -m pip install -r requirements.txt -r requirements-dev.txt
```

Create the local environment file:

```cmd
copy ..\.env.example .env
```

If `backend/.env` already exists, you can skip the copy command.

Configure the required local values in the backend environment file. Keep secrets private.

### 3. Initialize the Local Database

From the backend directory:

```cmd
.\.venv\Scripts\python -m app.db.migrate
```

This initializes or updates the local database schema.

**Important:** This command is intended for local development in these instructions. Do not point it at the production database.

### 4. Start the Backend

```cmd
.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

Local backend:

`http://127.0.0.1:8000`

Health endpoint:

`http://127.0.0.1:8000/api/health`

Local interactive API documentation:

`http://127.0.0.1:8000/docs`

Keep this terminal running.

### 5. Configure and Start the Frontend

Open a second terminal from the project root:

```cmd
cd frontend
```

Install frontend dependencies:

```cmd
npm install
```

Start the development server:

```cmd
npm run dev
```

Local frontend:

`http://localhost:5173`

The Vite development server proxies API requests to the local backend. Leave `VITE_API_URL` empty for this development setup unless your configuration requires otherwise.

---

## Environment Configuration

DukaanIQ AI uses environment variables to separate application configuration from source code.

### Backend Variables

| Variable | Purpose |
|---|---|
| `APP_ENV` | Application environment |
| `JWT_SECRET` | Authentication signing secret |
| `DATABASE_URL` | Database connection |
| `CORS_ORIGINS` | Allowed frontend origins |
| `AI_PROVIDER` | Transaction parser provider selection |
| `APP_TIMEZONE` | Application timezone |
| `RATE_LIMIT_TRUST_PROXY` | Trusted proxy configuration |

Optional external parser configuration:

| Variable | Purpose |
|---|---|
| `AI_PROVIDER_URL` | External parser endpoint |
| `AI_PROVIDER_API_KEY` | External parser credential |

### Frontend Variables

| Variable | Purpose |
|---|---|
| `VITE_API_URL` | Backend API base URL |

### Environment Security

- Never commit real `.env` files.
- Never publish database connection strings.
- Never expose JWT secrets.
- Never place backend credentials in frontend environment variables.
- Keep production secrets in the backend deployment environment.
- Use `.env.example` only for safe configuration templates.

---

## Production Deployment

DukaanIQ AI currently uses Vercel and Neon for its existing production setup.

### Live Application

**Frontend**

https://dukaandiq-web.vercel.app

**Backend API**

https://dukaaniq-api-live.vercel.app

**API Health**

https://dukaaniq-api-live.vercel.app/api/health

**API Readiness**

https://dukaaniq-api-live.vercel.app/api/ready

### Hosting Architecture

| Component | Production Service |
|---|---|
| Frontend | Vercel Hobby |
| Backend API | Vercel Hobby |
| Database | Existing Neon PostgreSQL branch |
| Local Development Database | SQLite |

### Production Database Safety

The application does not automatically migrate or rewrite production database rows when the API starts.

Schema changes are performed through an explicit migration command.

The production database has already been migrated and verified.

Do not execute production migrations as part of normal application startup or routine deployment.

Production schema changes require an intentional, approved operation.

### Hosting Notes

- The existing production database is hosted on Neon.
- The frontend and backend API are hosted on Vercel.
- AWS infrastructure is not connected to the current production application.
- Render is not used for current production hosting.
- Vercel Hobby has usage limits and may introduce cold starts.

For deployment details, read [docs/deployment.md](docs/deployment.md) and [docs/MANUAL_DEPLOYMENT_GUIDE.md](docs/MANUAL_DEPLOYMENT_GUIDE.md).

---

## Testing

DukaanIQ AI includes backend and frontend tests.

Run checks locally after installing the project dependencies.

### Backend Tests

From the repository root:

```cmd
cd backend
.\.venv\Scripts\python -m pytest
```

### Frontend Type Checking

From the frontend directory:

```cmd
cd frontend
npm run typecheck
```

### Frontend Tests

```cmd
npm test
```

### Frontend Production Build

```cmd
npm run build
```

These commands describe how to run the checks. Their inclusion in this README does not mean that every test has been executed successfully in every environment.

---

## Security and Privacy

DukaanIQ AI handles business records, customer information, and financial transactions.

Security and data integrity are important parts of the application.

The repository includes application-level mechanisms for areas such as:

- Authentication and session handling.
- API request validation.
- Business transaction validation.
- Database access.
- Error handling.
- Rate limiting.
- Environment-based secret configuration.

The application also uses explicit transaction confirmation so extracted information can be reviewed before saving.

Users should:

- Keep credentials private.
- Avoid using real customer information in public demonstrations.
- Never upload private database files to GitHub.
- Keep environment files out of source control.
- Protect access to their shop-management accounts.

For implementation details, consult the backend source and project documentation.

---

## Current Limitations

DukaanIQ AI is an evolving project. Its current limitations should be understood clearly.

- The default transaction assistant uses local rule-based parsing rather than a trained machine-learning language model.
- The parser's understanding depends on supported transaction wording and implemented rules.
- Optional external parser functionality requires separate provider configuration.
- External parser availability depends on the selected provider.
- The application does not connect to AWS production infrastructure.
- The application does not use Render for current production hosting.
- Local development uses SQLite, while production uses the existing Neon PostgreSQL database.
- Production hosting is subject to Vercel Hobby usage limits.
- Business insights depend on the accuracy and completeness of recorded transactions.

The project focuses on reliable shop-management workflows and transparent financial calculations rather than claiming that AI can independently guarantee business accuracy.

---

## Documentation

Additional technical documentation is available in the repository:

| Document | Description |
|---|---|
| [Architecture](docs/architecture.md) | Application architecture and system design |
| [Deployment](docs/deployment.md) | Current production architecture and deployment information |
| [Manual Deployment Guide](docs/MANUAL_DEPLOYMENT_GUIDE.md) | Manual deployment guidance |

---

## Contributing

Contributions, suggestions, bug reports, and improvements are welcome.

To contribute:

1. Fork the repository.
2. Create a feature branch.
3. Make your changes.
4. Run relevant backend and frontend checks.
5. Submit a pull request explaining the changes.

Please avoid committing:

- `.env` files.
- API keys and credentials.
- Private customer information.
- Local database files.
- Generated build artifacts.

---

## License

Check the repository for an applicable license before redistributing or reusing this project's source code.

---

## Project Links

**GitHub Repository:**  
https://github.com/codewithsami1234/DukaanIQ-AI

**Live Application:**  
https://dukaandiq-web.vercel.app

**Backend API:**  
https://dukaaniq-api-live.vercel.app

---

<p align="center">

### DukaanIQ AI

*Your Shop. Your Numbers. Your Intelligence.*

Built to make everyday shop management smarter, simpler, and more accessible.

</p>
