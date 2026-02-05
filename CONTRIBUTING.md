# Contributing to OpenMaris

Thank you for your interest in contributing to OpenMaris! This document provides guidelines and instructions for contributing.

## Development Setup

### Prerequisites

- Python 3.10 or higher
- [uv](https://github.com/astral-sh/uv) package manager

### Getting Started

```bash
# Clone the repository
git clone https://github.com/jiancui-research/open_maris_beta.git
cd open_maris_beta

# Install all dependencies (including dev tools)
uv sync --all-extras

# Verify installation
uv run pytest tests/
```

## Code Style

### Type Hints

All functions must have type hints:

```python
def execute_action(self, action: Action) -> bool:
    ...
```

### Docstrings

Public methods require docstrings:

```python
def capture_and_log(self, action: Action) -> bool:
    """
    Capture action, check policy, log if allowed.

    Args:
        action: Action to process

    Returns:
        True if allowed, False if blocked
    """
```

### Formatting and Linting

We use [ruff](https://github.com/astral-sh/ruff) for linting:

```bash
# Check for issues
uv run ruff check openmaris/

# Auto-fix issues
uv run ruff check --fix openmaris/
```

We use [mypy](https://mypy-lang.org/) for type checking:

```bash
uv run mypy openmaris/
```

## Testing

### Running Tests

```bash
# Run all tests
uv run pytest tests/

# Run with coverage
uv run pytest tests/ --cov=openmaris

# Run specific test file
uv run pytest tests/test_agent.py

# Run with verbose output
uv run pytest tests/ -v
```

### Writing Tests

- All new features must include tests
- Bug fixes should include a regression test
- Tests go in the `tests/` directory
- Use `pytest` conventions

## Submitting Changes

### Before Submitting a PR

1. **Run the full test suite:**
   ```bash
   uv run pytest tests/
   ```

2. **Run the linter:**
   ```bash
   uv run ruff check openmaris/
   ```

3. **Run the type checker:**
   ```bash
   uv run mypy openmaris/
   ```

4. **Ensure your changes don't break existing functionality**

### Pull Request Process

1. Fork the repository
2. Create a feature branch from `main`:
   ```bash
   git checkout -b feature/your-feature-name
   ```
3. Make your changes with clear, descriptive commits
4. Push to your fork and open a Pull Request
5. Fill out the PR template completely
6. Wait for review and address any feedback

### Commit Message Guidelines

Write clear, concise commit messages:

- Use the imperative mood ("Add feature" not "Added feature")
- Keep the first line under 72 characters
- Reference issues when applicable (`Fixes #123`)

Examples:
```
Add MFOTL policy validation for tool arguments
Fix reference monitor race condition in async execution
Update A2A client to handle timeout errors
```

## Reporting Issues

### Bug Reports

When reporting bugs, please include:

- Python version (`python --version`)
- OpenMaris version
- Operating system
- Minimal reproducible example
- Expected vs actual behavior
- Full error traceback if applicable

### Feature Requests

For feature requests, please describe:

- The problem you're trying to solve
- Your proposed solution
- Any alternatives you've considered

## Questions?

- Open a [GitHub Issue](https://github.com/jiancui-research/open_maris_beta/issues) for bugs or feature requests
- Check existing issues before creating new ones

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
