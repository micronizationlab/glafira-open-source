# Legacy product migration register

**Purpose:** preserve unimplemented owner product concepts while keeping the new open-source platform clean of legacy implementation coupling.

| Legacy subject | New home | Migration treatment | Implementation gate |
|---|---|---|---|
| ВодородАктив | [Dedicated specification](HYDROGEN_ACTIVE_SPEC.md) | Product knowledge, evidence/claims provenance, SKU and commerce boundaries only | Product data model + evidence/claim review + privacy and marketplace compliance |
| Кадровик / HR Intelligence | [Product family and roles](PRODUCT_FAMILY_AND_ROLES.md#кадровик--product-boundary) | Stable ID, source-grounded contact/organization knowledge, timeline, authorized OSINT and review queue | Core/Bridge, connector permissions, privacy review, identity-resolution and acceptance tests |
| Token | [Dedicated specification](TOKEN_NETWORK_SPEC.md), [product family and roles](PRODUCT_FAMILY_AND_ROLES.md#token--product-boundary) and existing `docs/economy/TOKEN_ECONOMY.md` | Internal utility-credit concept, ledger invariants, service tariffs and entitlement boundary | Independent legal/economic/security/abuse review; no live issuance or payments before approval |
| Врач | Same catalogue; ID `medical-guide` | Knowledge and safety requirements, not clinical implementation | Clinical safety and privacy review |
| Юрист / Адвокат | Same catalogue; ID `legal-advocate` | Jurisdiction-aware research and draft support requirements | Legal scope and jurisdiction review |
| Банкир | Same catalogue; ID `banker` | Finance/accounting support and no-autonomous-money-action boundary | Financial-data security and jurisdiction review |
| Пресс-секретарь | Same catalogue; ID `press-secretary` | Draft-first communications and approved channel connector design | Official API and per-channel capability/approval tests |
| SMM-менеджер | Same catalogue; ID `smm-manager` | Separate marketing strategy/content/analytics role; do not merge with model provider | Channel policy, analytics provenance and ad-spend authorization |
| Коммерческий директор | Same catalogue; ID `commercial-director` | Commercial planning and coordination | Verified source data and owner approval for commitments |

## Migration rules

1. Do not copy Kotlin/Android/Windows implementation classes from the legacy application into this repository.
2. Do not import old package names, dependency graphs, credentials, endpoints, databases or assumed runtime behavior.
3. Reuse domain concepts only after mapping them to the new architecture and versioned contracts.
4. Keep product knowledge and platform infrastructure separate. A future product may use Core/Bridge/Memory but does not own them.
5. Every migrated requirement must be labelled as owner direction, proposed design, open decision or implementation evidence.
6. Do not silently activate a role or expose UI controls for unavailable integrations.
7. Keep old-repository provenance links in this register and preserve source history; do not delete or rewrite the legacy source.
