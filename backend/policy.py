"""Phase 3 allowlist. A decision binds the principal, action and exact resource."""
RULES = {
    ("email", "email.read", "demo-inbox"): "ALLOW",
    ("finance", "finance.summary", "demo-invoices"): "ALLOW",
    ("finance", "finance.export", "demo-invoices"): "REQUIRE_APPROVAL",
    ("database", "database.count", "demo-invoices"): "ALLOW",
}


def evaluate(agent, action, resource):
    return RULES.get((agent, action, resource), "BLOCK")
