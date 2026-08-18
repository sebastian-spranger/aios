# Security policy

AIOS handles credentials, local project context, model output, and approval
actions. Please do not disclose vulnerabilities in a public issue if they
could expose secrets, private data, or an action endpoint.

Open a private security report through the repository hosting provider, or
contact the maintainer before publishing details. Include a minimal
reproduction, affected component, impact, and a suggested mitigation when
available.

Never include API keys, auth tokens, database files, personal project exports,
or full production logs in a report.

## Release checklist

- Rotate any credential that has appeared in a local file, terminal output, or
  commit history.
- Verify `.env`, `.env.local`, databases, logs, caches, and build output are not
  staged.
- Run a secret scanner against the exact staged diff.
- Review CORS origins, authentication settings, and Docker mounts.
- Treat model output as untrusted data and keep approval gates around external
  or irreversible actions.
