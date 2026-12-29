# Agent instructions

- Treat each `ai-ready` issue as one bounded change and open exactly one pull request for it.
- Read the issue's acceptance criteria, restrictions, and validation command before editing.
- Do not modify secrets, authentication, permissions, GitHub Actions, infrastructure, or database migrations unless a human explicitly approves that scope.
- Never add real credentials, personal data, or non-public code to this public laboratory repository.
- Keep dependencies minimal. The current application and tests use only the Python standard library.
- Run `python -m unittest discover -s backend -p 'test_*.py'` before proposing a pull request.
- Do not merge pull requests or weaken CI, repository permissions, or review requirements.
