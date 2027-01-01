# study-coord

Research study coordination manager.

## Overview

`study-coord` is a Python-based application designed to help manage and coordinate research studies. It provides a user-friendly interface for tracking studies, researchers, and participants using a clean MVVM architecture.

## Features

- **Study Management**: Comprehensive tracking of study information including name, sponsor, dates, and comments. Now includes **Protocol Deviation** and **Monitoring Visit** tracking.
- **Researcher Management**: Manage teams of researchers with role-based details and contact information.
- **Patient Management**: Comprehensive tracking of participants with dedicated sub-grids for **Visits** and **Adverse Events** (Clinical Events).
- **Global Dashboard**: Real-time summary of studies, patients, researchers, visits, and events across the entire project or per-study metrics.
- **User & Admin Management**: Robust **Role-Based Access Control (RBAC)** with a dedicated admin interface for managing users and roles.
- **Security**: Secure authentication with password hashing and automatic **inactivity session timeout** for enhanced data protection.
- **Data Export**: Built-in support for exporting study data, monitoring logs, user lists, and event records to **Excel** for external reporting and analysis.
- **Interactive UI**: Data-rich interface powered by NiceGUI and AgGrid with flexible layouts, splitters, and dynamic data binding for efficient data navigation.
- **Clean Architecture**: Strictly follows the **MVVM** (Model-View-ViewModel) and **Repository** patterns, utilizing asynchronous database operations and externalized SQL scripts.
- **Developer Guides**: Comprehensive "Agent Skills" documentation for consistent implementation of new features.
- **Knowledge Graph**: Integrated with `code-review-graph` for advanced code analysis and structural insights.

## Tech Stack

- **Language**: Python 3.14+
- **UI Framework**: [NiceGUI](https://nicegui.io/) (3.14.0+)
- **Data Grid**: AgGrid (via NiceGUI)
- **Database**: [PostgreSQL](https://www.postgresql.org/) (direct connection)
- **Build Tool**: [uv](https://github.com/astral-sh/uv)
- **Deployment**: [Fly.io](https://fly.io/)
- **Code Analysis**: [code-review-graph](https://github.com/astral-sh/code-review-graph)

## Getting Started

### Prerequisites

- Python 3.14 or higher
- [uv](https://github.com/astral-sh/uv) installed
- A container runtime (e.g., Docker)

### Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/study-coord.git
   cd study-coord
   ```

2. Install dependencies:
   ```bash
   uv sync
   ```

### Configuration

The application uses environment variables for configuration. You can create an `.env` file in the root directory:

```env
POSTGRES_URL=postgresql://user:password@host:port/db
# OR individual components:
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=your-db
POSTGRES_USER=your-user
POSTGRES_PASSWORD=your-password
```

When a PostgreSQL connection is opened, the application executes the SQL files in
`db/sevalla/initialization` in filename order. Keep each file to one repeatable SQL
statement and use a three-digit numeric prefix that increases by ten (for example,
`010_create_user_table.sql`, `020_create_study_table.sql`).

### Running the Application

To start the application, run:

```bash
uv run python app/main.py
```

The web interface will typically be available at `http://localhost:8080`.

## Project Structure

- `app/`: Main application directory
  - `src/`: Main source code
    - `dtos/`: Data Transfer Objects for type-safe data handling
    - `models/`: Core data models
    - `repositories/`: PostgreSQL repository implementations (Supabase deprecated)
    - `viewmodels/`: ViewModels handling logic and state (MVVM)
    - `views/`: UI components and layouts (NiceGUI)
    - `tools/`: Utility functions (Excel export, messaging, etc.)
  - `tests/`: Automated test suite
  - `images/`: Application assets and icons
  - `main.py`: Application entry point
- `docs/`: Project documentation (Architecture, Schema, Messaging)
- `db/`: SQL schema and migrations for PostgreSQL (Supabase deprecated)
- `AGENTS.md`: Development guidelines and project rules
- `Dockerfile`: Container configuration
- `fly.toml`: Fly.io deployment configuration

## Knowledge Graph

This project uses `code-review-graph` to maintain a structural understanding of the codebase. It helps in:
- Identifying the impact radius of changes.
- Detecting architectural patterns and antipatterns.
- Providing context-aware code reviews.

Refer to `AGENTS.md` for more details on using graph tools.

## License

This project is licensed under the MIT License – see the [LICENSE](LICENSE) file for details.
