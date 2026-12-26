# Contributing to JPRando

Thank you for your interest in contributing to JPRando! Whether you're reporting a bug, suggesting a feature, improving documentation, or submitting code, your help is appreciated.

## Reporting Bugs & Suggesting Features

Before opening a new issue, please check the [existing issues](https://github.com/Anguirel86/jprando/issues) to see if your topic has already been reported or discussed.

* **Bug Reports:** Include the seed/settings used, what happened versus what you expected, and any relevant error tracebacks or emulator details.
* **Feature Requests:** Describe the proposed feature and how it fits into standalone or Archipelago multiworld gameplay.

## Development Setup

1. **Fork & Clone:** Fork the repository on GitHub and clone your fork locally:
   ```bash
   git clone https://github.com/<your-username>/jprando.git
   cd jprando
   ```
2. **Python Version:** Ensure you are using **Python 3.12 or newer** (`requires-python = ">= 3.12"`).
3. **Install Dependencies:** Create a virtual environment and install the package in editable mode with development dependencies:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   python -m pip install --upgrade pip
   pip install -e ".[dev]"
   ```

> [!IMPORTANT]
> Never commit copyrighted SNES ROM files, extracted game assets, or generated seed ROMs to the repository.

## Code Quality & Testing

All pull requests run through GitHub Actions CI (`test-and-lint`). Before submitting a PR, please run the same checks locally:

* **Formatting & Linting (Ruff):**
  ```bash
  ruff format --check .
  ruff check .
  ```
* **Type Checking (basedpyright):**
  ```bash
  basedpyright
  ```
* **Unit Tests (pytest):**
  ```bash
  pytest
  ```

*(Note: `src/jprando/asm/*` is third-party assembler code and is excluded from Ruff and basedpyright checks.)*

## Pull Request Process

1. Create a feature or fix branch from `master` (`git checkout -b fix/short-description` or `feat/short-description`).
2. **Use `jprando.asm` for Assembly Patches:** All 65816 assembly routines and ROM hooks must be written using the built-in `jprando.asm` assembler rather than raw hex byte arrays or external binary patch files (such as `.ips` or `.bps`). Keeping patches in Python makes hooks readable, self-documenting, and easy to debug.
3. Keep commits focused and well-documented—especially when adding or modifying ROM memory addresses or hooks.
4. Update or add unit tests in `tests/` for new logic, and update the design docs in `docs/dev/` if you change core systems (such as item delivery or entrance mapping).
5. Open a pull request against `master` with a clear summary of your changes and why they are needed.

## AI-Assisted Contributions

Using AI tools to assist with coding, refactoring, or drafting documentation is completely fine. However, you remain fully responsible for any code or documentation you submit:

* **Review & Verify:** Carefully review all AI-generated output before opening a pull request, and verify that all Ruff, basedpyright, and pytest checks pass.
* **Understand Your Submission:** Make sure you understand how your code works—especially 65816 assembly hooks, ROM addresses, and logic rules—and ensure any generated documentation accurately reflects the implementation.
* **No Blind Submissions:** Unreviewed "drive-by" PRs or hallucinated ROM addresses/APIs will be closed.


## Architecture & Design Docs

If you're diving into the codebase for the first time, check out the developer documentation in `docs/dev/`:

* [World Entity Tables (Outdoors)](./entitytables.md)
* [Item Delivery Pipeline](./item-delivery.md)
* [Entrance Randomization](./entrancerando.md)

## License

By contributing to JPRando, you agree that your contributions will be licensed under the project's [MIT License](../../LICENSE).
