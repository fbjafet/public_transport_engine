# What I fixed, and why

## 1. Missing authentication and authorisation

I added sign-in with password hashes, server-side user lookup, role checks and a CLI command for creating users; there is no public registration route. All application pages now require authentication, while only administrators and dispatchers can perform operational actions. I also enabled CSRF protection on POST requests, added safer session-cookie settings and disabled Flask debug mode.

## 2. Cross-site scripting in the live dispatch feed

I removed the use of `innerHTML` for server-sent event content and moved the dashboard event handler into a separate JavaScript file. Event content is now inserted through DOM nodes using `textContent`, so untrusted route summaries and alert messages are displayed as text rather than interpreted as HTML. I also added a restrictive Content Security Policy that permits scripts and styles only from the application's own origin.

## 3. AI-driven and inconsistent route status

I removed the AI-generated route-status decision from the disruption analysis and added strict validation for AI severity, summaries and channel-specific message lengths. Route status is now changed only through an authenticated dispatcher action, and resolving one incident no longer assumes that the route is normal while another incident may remain open. AI-generated alert text remains a draft for a dispatcher to review before marking it published.

# What I am knowingly leaving, and why

- **External alert delivery is not implemented.** The existing application has no SMS gateway or signage provider integration, so “published” still means that the record was marked published in the database and an in-app event was emitted. I have made this limitation explicit in the interface rather than pretending that passengers were notified.
- **The SSE broker is still in memory and single-process.** It is adequate for a local prototype, but it will not reliably broadcast between multiple WSGI workers or application instances. Replacing it with Redis, PostgreSQL notifications or a managed message broker is a separate deployment-level change.
- **Login rate limiting and account lifecycle workflows are not included.** Users are created through the CLI and there is no password-reset, account-lockout or self-service registration process. Those controls need to be designed around the organisation's identity-management requirements.
- **AI classification is still fallible.** Validation prevents malformed output from changing data shape, and AI can no longer set the route status, but severity and passenger-message wording can still be factually wrong. Dispatchers must verify the incident details and each alert before publication; the keyword-based fallback is intentionally only an advisory aid.
- **Route-status changes are not yet audited as a separate history.** The current model stores the latest route status but not a tamper-evident record of who changed it, when, or why. An operational audit log should be added before relying on this system for regulated dispatch operations.
- **The existing database setup is not a full migration or high-availability strategy.** The new user table is created with `create_all()`, but schema migrations, replica consistency, backups and restore testing remain deployment responsibilities.
- **Other issues from the original review remain outside this patch.** These include pagination and query optimisation, indexes, trip-time filtering, and more comprehensive automated tests. They should be handled in separate changes so this security patch remains reviewable.
