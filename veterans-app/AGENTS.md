# Veterans app instructions

This folder is the Python application; the repository root is the static personal website.

- Keep the app small and use clear Python, parameterized SQL, and marimo cells.
- Manage packages with uv and record dependencies in pyproject.toml.
- Check compensation calculations against the linked official VA tables.
- Keep the effective date and source visible alongside rate estimates.
- Fetch housing rates from VA's public GI Bill data service using the training campus ZIP; never infer them from home ZIP. Keep actual-payment entry for exceptions and outages.
- Keep personal inputs in the current app session; never send salary or deductions to an external API. Do not put real budgets or credentials into source, logs, fixtures, or commits.
- Discount descriptions must have an official public source URL and a review date. Do not collect private account pages or redemption codes.
- Run the app and calculation checks after changes, and commit each completed change separately.
