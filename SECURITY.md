# Security Policy

## Reporting a vulnerability

Please **do not** open a public GitHub issue for security problems.

Instead, use GitHub's private vulnerability reporting on this repository:
**Security → Report a vulnerability** (or email the maintainer listed on the GitHub profile of
[@naitik7844](https://github.com/naitik7844)).

Include:

- A short description of the issue and its impact
- Steps to reproduce (URL, role and account used)
- Any proof-of-concept details or screenshots

You can expect an acknowledgement within a few days. Please give the maintainer a reasonable
window to fix the issue before disclosing it publicly.

## Scope

This repository includes a **public demo deployment** at <https://society-connect-zeta.vercel.app>
that runs on seeded demo data with demo logins. Reports about the demo deployment are welcome, but
please do not upload real personal data, run destructive scans, or attempt to disrupt the service.

Out of scope for this policy:

- Missing hardening headers or best-practice suggestions without a concrete exploit
- Reports generated solely by automated scanners without a demonstrated impact
- Issues in third-party services (Vercel, TiDB Cloud, Supabase, Razorpay)

## Handling secrets

- Never commit a real `.env` file, API keys, database passwords or service-role keys.
- Only `.env.example` is tracked in git.
- If you believe a secret was committed, rotate it immediately and report it privately.
