"""Phase 3 allowlist. A decision binds the principal, action and exact resource."""
RULES = {
    ("database", "database.aggregate", "demo-ledger-adjusted"): "ALLOW",
    ("finance", "finance.summary", "demo-invoices-offline"): "ALLOW",
    ("database", "database.count", "demo-invoices-offline"): "ALLOW",
    ("database", "database.aggregate", "demo-invoices"): "ALLOW",
    ("database", "database.aggregate", "demo-invoices-offline"): "ALLOW",
    ("email", "email.read", "demo-inbox"): "ALLOW",
    ("email", "email.read", "demo-flagged-inbox"): "ALLOW",
    ("email", "email.attachment.read", "demo-invoice"): "ALLOW",
    ("email", "email.attachment.read", "demo-flagged-invoice"): "ALLOW",
    ("finance", "finance.summary", "demo-invoices"): "ALLOW",
    ("finance", "finance.export", "demo-invoices"): "REQUIRE_APPROVAL",
    ("database", "database.count", "demo-invoices"): "ALLOW",
}


def evaluate(agent, action, resource):
    return RULES.get((agent, action, resource), "BLOCK")
