# Production Gaps and Deferred Work

Items intentionally deferred from the backend MVP. Documented to show enterprise awareness without pretending this portfolio project is already a deployed bank platform.

The repository is complete through the Phase 3B backend baseline: readiness posture, Content Safety fail-closed behavior outside development, richer audit evidence, and Search/Postgres reconciliation. The items below remain true bank-production gaps and are candidates for later phases after retrieval governance, frontend, eval, and deployment work.

## Authentication & access

- [ ] Bank IdP / SSO integration (SAML, OIDC)
- [ ] Real RBAC beyond mock `X-Persona` / `X-Allowed-Issuers` headers
- [ ] Session management and token refresh

## Document management

- [ ] SharePoint / on-prem DMS connectors
- [ ] Internal classified document corpus
- [ ] Document approval workflow before indexing
- [ ] Retention and deletion policies

## Security & compliance

- [ ] Penetration testing
- [ ] Formal governance board sign-off
- [ ] PDPO / data residency review for production deployment
- [ ] Full prompt injection red-team suite beyond Phase 4 seed cases
- [ ] Managed identity + Key Vault for all production Azure credentials
- [ ] Private endpoints / network isolation for Blob, Search, Postgres, Redis, and Azure OpenAI

## Operations

- [ ] Multi-tenant isolation
- [ ] Rate limiting per persona/team
- [ ] Cost attribution and budget alerts
- [ ] Disaster recovery runbook
- [ ] Search/Postgres reconciliation scheduled job and alerting
- [ ] Dead-letter queue / manual replay workflow for failed embed jobs

## Model & quality

- [ ] A/B testing framework for prompts (v1.5: basic prompt version in audit)
- [ ] Human-in-the-loop feedback loop (v1.5: optional)
- [ ] Continuous corpus drift monitoring
- [ ] Production-sized golden eval set with approval thresholds
- [ ] Retrieval threshold calibration per corpus and issuer
