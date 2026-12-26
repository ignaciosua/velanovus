# Security Policy

## Threat model

Velanovus is a **local application for the people who use one computer**:

- The web server, the model server and the experts listen only on `127.0.0.1`, unless you turn on use
  from your phone at home (below). The model server and the experts need a
  random key that changes on every start and is never in a command line.
- Requests with an unknown `Host` are rejected, so a website cannot reach the app through your
  browser (DNS rebinding). The session cookie is `HttpOnly` and `SameSite=Strict`.
- **Phone at home is off by default** (`velanovus setup --lan`). It adds one HTTPS port for your home
  network. Only devices paired with a one-time code from the computer get in, each with its own key
  that you can remove. They cannot use the folder agent, scheduled tasks or diagnostics.
- The page loads nothing from other sites. There is no telemetry.
- Model output is untrusted. Text is shown without its HTML. Games and simulations written by the
  model run in a sandboxed frame without network or access to the app, its session or its API.
- The model chooses among built-in experts. They work on the files of the conversation.
- Running Python code is **off by default**. If you turn it on, it runs in a `bubblewrap` sandbox
  without network or your files.
- Internet experts are **off by default**. They refuse addresses of your own computer or network,
  except the search server you configure.
- Archives are unpacked with checks against unsafe paths, links and zip bombs.
- Downloaded models are checked against a pinned SHA-256. Sources that change often (GeoNames,
  Wikipedia) are the exception: [docs/models.md](docs/models.md) says how each is checked.
- The compatible API (`/api/v1`) accepts requests from any web page that has your key. Treat the key
  like a password; you can revoke it in *Your data*.
- **Guardian mode is off by default** (`guardian: "off"`, see [docs/guardian.md](docs/guardian.md)). When enabled,
  deterministic Go sensors watch Velanovus integrity (and optionally user-level persistence, downloads, processes
  and local ports), plus a read-only **ALL IN** deep hunt that requires explicit user confirmation, stays strictly
  on this computer, and never modifies or deletes anything automatically. The local AI only explains findings and
  cannot silence alerts or execute actions.

Not covered: other programs running as your own user, which can read your files anyway, and exposing
Velanovus to a network in any other way than `--lan`, which is unsupported.

## Reporting a vulnerability

Please report vulnerabilities privately through GitHub's
**"Report a vulnerability"** button (Security tab → Advisories) of this repository.
Do not open a public issue for security problems.

Include the version (`velanovus --version`), steps to reproduce and the impact.
Never include personal data, real conversations or keys in a report.
