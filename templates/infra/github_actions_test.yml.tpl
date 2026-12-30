name: Odoo CI
# Replace {{ odoo_version }} with the target Odoo version (e.g., 18.0)
# Copier: PYTHON_VERSION below defaults to 3.10. Change it before the first
# run when the module targets 19.0 ("3.11") or 20.0 ("3.12").

on:
  push:
    branches:
      - main
      - "{{ odoo_version }}"
  pull_request:
    branches:
      - main
      - "{{ odoo_version }}"

jobs:
  superskill-check:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Run odoo-superskill check
        uses: CodeForUsers/odoo-dev-superskill/.github/actions/odoo-superskill-check@main
        with:
          # Replace module with your addon technical name or module path
          module-path: module
          odoo-version: "{{ odoo_version }}"

  test:
    runs-on: ubuntu-latest
    env:
      ODOO_VERSION: "{{ odoo_version }}"
      # Copier action: keep "3.10" for Odoo 14.0, 15.0, 16.0, 17.0 and 18.0.
      # Replace this value before the first run when {{ odoo_version }} is:
      #   19.0 -> "3.11"
      #   20.0 -> "3.12"
      PYTHON_VERSION: "3.10"

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: ${{ env.PYTHON_VERSION }}
          cache: "pip"

      - name: Install dependencies
        run: |
          pip install --upgrade pip
          pip install flake8
          pip install setuptools wheel

      - name: Run Flake8
        run: flake8 .

      # Default path: plain Odoo tests (no OCA Travis/MQT scripts required)
      - name: Run Odoo module tests
        run: |
          # Replace module with your addon technical name
          odoo -i module --test-enable --stop-after-init

      # --- Optional: OCA maintainer-quality-tools (MQT) ---
      # Uncomment the steps below to use OCA's Travis helpers instead of the command above.
      #
      # - name: Checkout OCA/maintainer-quality-tools
      #   uses: actions/checkout@v4
      #   with:
      #     repository: OCA/maintainer-quality-tools
      #     path: maintainer-quality-tools
      #     ref: master
      #
      # - name: Install maintainer-quality-tools
      #   run: |
      #     export VERSION=${{ env.ODOO_VERSION }}
      #     bash maintainer-quality-tools/travis/install_mqt.sh
      #
      # - name: Run Odoo Tests (MQT)
      #   run: |
      #     export VERSION=${{ env.ODOO_VERSION }}
      #     # Tests all modules in the repository
      #     # export EXCLUDE="module_to_skip"
      #     bash maintainer-quality-tools/travis/test_server.sh