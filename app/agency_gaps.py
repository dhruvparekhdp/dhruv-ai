"""Which agency models have a store, and which are still model-only."""

from __future__ import annotations

from agency.models import Model

IMPLEMENTED = {
    "AccessItem",
    "Approval",
    "Approver",
    "Brand",
    "BrandProfile",
    "CalendarSlot",
    "Channel",
    "ChannelTemplate",
    "Client",
    "Contact",
    "ContentItem",
    "ContentRevision",
    "TemplateField",
}

MISSING = {
    "Campaign",
    "Competitor",
    "ContentIdea",
    "Deliverable",
    "Estimate",
    "EstimateLine",
    "KPIDefinition",
    "Lead",
    "LeadStageHistory",
    "MetricEntry",
    "Project",
    "ResearchNote",
    "ServiceTemplate",
    "Task",
    "Template",
}


def gaps() -> dict[str, list[str]]:
    """Every Model subclass is either implemented or listed as missing."""
    names = {item.__name__ for item in Model.__subclasses__()}
    known = IMPLEMENTED | MISSING
    return {
        "implemented": sorted(IMPLEMENTED & names),
        "missing": sorted(MISSING & names),
        "unlisted": sorted(names - known),
    }
