# Production Gaps (v2)

Items intentionally deferred from MVP. Documented to show enterprise awareness — not faked in v1.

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
- [ ] Prompt injection red-team suite

## Operations

- [ ] Multi-tenant isolation
- [ ] Rate limiting per persona/team
- [ ] Cost attribution and budget alerts
- [ ] Disaster recovery runbook

## Model & quality

- [ ] A/B testing framework for prompts (v1.5: basic prompt version in audit)
- [ ] Human-in-the-loop feedback loop (v1.5: optional)
- [ ] Continuous corpus drift monitoring
