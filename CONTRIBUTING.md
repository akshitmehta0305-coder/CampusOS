# Contributing to CampusOS

Thank you for your interest in contributing to **CampusOS**!

## Development Workflow

1. **Fork & Clone**
   ```bash
   git clone https://github.com/akshitmehta0305-coder/CampusOS.git
   cd CampusOS
   ```
2. **Create a Feature Branch**
   ```bash
   git checkout -b feat/your-feature-name
   ```
3. **Set Up Local Environment**
   - Create a Python 3.11+ virtual environment and install dependencies from `backend/requirements.txt`.
   - Copy `.env.example` to `.env` (never commit `.env` or real credentials).
4. **Verify Changes Before Submitting**
   - Run the full backend & RBAC integration test suite:
     ```bash
     pytest backend/tests -p no:cacheprovider -v
     ```
   - Verify database migrations apply cleanly:
     ```bash
     alembic -c backend/alembic.ini upgrade head
     ```
   - Confirm no hardcoded secrets, runtime `.db`/`.sqlite` files, or `.env` files are staged.
5. **Open a Pull Request**
   - Keep commits focused, describe the problem solved, and include test output or screenshots for UI changes.

## Honest Data & Privacy Guidelines
- Never commit real student PII, campus security schematics, or proprietary third-party partner data.
- Clearly distinguish simulated/demo seed values from verified operational telemetry.
