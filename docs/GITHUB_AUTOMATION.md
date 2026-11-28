# GitHub development and security automation

These repository settings and workflows support contributors. They do not add runtime dependencies or enable live execution in the simulator.

## Codespaces and local tests

The `.devcontainer/devcontainer.json` file provisions a Python 3.12 development container and installs `requirements-dev.txt`. The optional development dependency is `jsonschema`, which enables the workflow schema conformance tests. The simulator itself continues to use the Python standard library.

Run the same checks locally with:

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python -m unittest discover -s releases/v0.9/project/tests -v
python -m compileall -q engine tests releases/v0.9/project/engine
```

The Actions workflow runs those checks on Python 3.11 and 3.12 for pushes and pull requests. It grants read-only repository contents permission and cancels superseded runs on the same ref.

## Repository automation

Dependabot checks the root Python requirements and GitHub Actions weekly. Minor and patch updates are grouped to limit noisy pull requests. Major upgrades remain separate so they can be reviewed deliberately.

CodeQL scans Python on pull requests targeting `main`, pushes to `main`, and a weekly schedule. It uses the supported CodeQL Action v4. A workflow can submit scan results only when repository security settings and plan access permit code scanning.

`.github/copilot-instructions.md` provides project-specific guidance to compatible Copilot coding features. It is instructions text, not a bot or permission grant; availability depends on the user's GitHub plan and repository configuration. The issue forms and pull request template reinforce synthetic examples, offline testing, explicit handling of external effects, and compatibility claims limited to tested behavior.

## GitHub settings to review

Secret scanning and push protection were already enabled for this public repository when inspected. Dependabot vulnerability alerts and automated security updates are now enabled as well. The YAML file configures scheduled version-update PRs; the separate GitHub settings toggle controls vulnerability alerts and automated security-fix PRs.

For stronger protection of `main`, configure a branch ruleset in GitHub to require pull requests and passing CI checks. Choose review requirements that fit the number of maintainers; a mandatory approval can block merging when there is no second reviewer. This repository configuration is intentionally not encoded as a workflow, and no branch protection was changed as part of this tooling update.

## References

- [GitHub Codespaces dev containers](https://docs.github.com/en/codespaces/setting-up-your-project-for-codespaces/adding-a-dev-container-configuration/introduction-to-dev-containers)
- [GitHub Copilot repository instructions](https://docs.github.com/copilot/customizing-copilot/adding-repository-custom-instructions-for-github-copilot)
- [Code scanning workflow configuration](https://docs.github.com/en/code-security/reference/code-scanning/workflow-configuration-options)
- [CodeQL Action v3 deprecation announcement](https://github.blog/changelog/2025-10-28-upcoming-deprecation-of-codeql-action-v3/)
