"""R27 inputs for collective voice and descriptive differences among early societies."""

from . import expanded, historical, recipe

# Labels paraphrase the pinned V-Dem v16 country-year codebook, pp. 220–222.
FIELDS = {
    "civic": (
        "v2csprtcpt_ord",
        "Voluntary civic participation",
        221,
        {
            0: "Predominantly state-sponsored involvement",
            1: "Voluntary groups with few active members",
            2: "Diverse groups with little popular involvement",
            3: "Occasional involvement is commonplace",
        },
        "Describes the breadth of voluntary involvement in civil society organizations.",
    ),
    "consultation": (
        "v2cscnsult_ord",
        "Public policy consultation",
        220,
        {
            0: "Policymakers rarely consult organizations",
            1: "Organizations sometimes have a voice",
            2: "Major organizations routinely have a voice",
        },
        "Describes whether policymakers consult major civic organizations on policies affecting their members. Consultation leaves final decision authority open.",
    ),
}
VDEM = {
    slug: {
        "label": label,
        "codebook_page": page,
        "codes": codes,
        "meaning": meaning,
        "domain": "government_institutions",
        "kind": "ordinal",
        "unit": "source category",
    }
    for slug, label, page, codes, meaning in FIELDS.values()
}
INDICATORS = {
    "civic": "civic_association_participation",
    "consultation": "policy_consultation",
}

# Source counts and nominal states remain separate observations in the historical map.
EARLY = {
    "Settlement hierarchy": (
        "settlement_tiers",
        "Settlement hierarchy",
        "population",
        "settlement tiers",
        "Number of functionally distinct settlement tiers within the source polity. One tier can contain many settlements.",
    ),
    "Administrative levels": (
        "administrative_tiers",
        "Administrative hierarchy",
        "rights",
        "administrative levels",
        "Number of levels in the source polity’s administrative hierarchy. Local and customary governance can operate across any number of levels.",
    ),
    "markets": (
        "market_sites",
        "Market infrastructure",
        "economics",
        "source code",
        "Source evidence for markets. People could also exchange goods through households, gifts or other institutions.",
    ),
    "Nonwritten records": (
        "nonwritten_records",
        "Nonwritten recordkeeping",
        "rights",
        "source code",
        "Evidence of recording information without writing. This concerns a technology, independent of literacy or the sophistication of oral knowledge.",
    ),
}
HISTORICAL = {
    **recipe.HISTORICAL,
    "progress": [
        "ea030",
        "settlement_tiers",
        "administrative_tiers",
        "provisioning_profile",
        "market_sites",
        "nonwritten_records",
        "ea072",
        "assembly_decree",
        "ancient_life_band",
        "caries_people",
        *VDEM,
    ],
    "rights": [
        *recipe.HISTORICAL["rights"],
        "administrative_tiers",
        "nonwritten_records",
        "ea072",
        *VDEM,
    ],
    "material": [
        *recipe.HISTORICAL["material"],
        "ea030",
        "settlement_tiers",
        "market_sites",
    ],
    "participation": ["assembly_decree", "ea072", *VDEM],
    "effective_voice": ["assembly_decree", *VDEM],
    **{k: [v[0]] for k, v in FIELDS.items()},
}
OVERVIEW = {
    **historical.OVERVIEW,
    "rights": [
        *historical.OVERVIEW["rights"],
        "administrative_tiers",
        "nonwritten_records",
        "ea072",
    ],
    "material": [
        *historical.OVERVIEW["material"],
        "ea030",
        "settlement_tiers",
        "market_sites",
    ],
}
PLAN = recipe.Recipe(
    "resident-conditions-three-pillars-v4",
    {
        **expanded.V2.branches,
        "rights": (
            "Human rights & governance",
            ["integrity", "expression", "justice", "equality", "participation"],
        ),
        "participation": ("Political participation", ["suffrage", "effective_voice"]),
        "effective_voice": ("Effective participation", ["civic", "consultation"]),
    },
    {
        **expanded.V2.measures,
        **{
            k: (v[1], "V-Dem ordinal points", 0, max(v[3]), "linear")
            for k, v in FIELDS.items()
        },
    },
    {**expanded.V2.indicators, **INDICATORS},
    HISTORICAL,
)
CONCEPTS = {
    **expanded.CONCEPTS,
    "rights": "Combines bodily freedom, expression and conscience, justice, civil liberties across classes and political participation.",
    "participation": "Gives equal weight to legal voting eligibility and evidence of civic voice in practice.",
    "effective_voice": "Combines voluntary involvement in civic organizations and their voice in policymaking. Group inclusion and binding authority need separate evidence.",
}
PROVIDERS = {
    **expanded.PROVIDERS,
    **{k: "V-Dem v16 · " + v[1] for k, v in FIELDS.items()},
}


def add_ledger(tree, refs):
    sections = {s["id"]: s for d in tree["domains"] for s in d["subdomains"]}
    concepts = {v[0]: INDICATORS[k] for k, v in FIELDS.items()}
    concepts["ea030"] = "settlement_mobility"
    layers = {v[0]: "participation" for v in FIELDS.values()}
    layers.update(
        ea030="settlement_context",
        settlement_tiers="settlement_context",
        administrative_tiers="institutional_context",
        market_sites="economic_context",
        nonwritten_records="institutional_context",
    )
    for slug, section in layers.items():
        ref = refs["condition:" + slug]
        source = ref["sources"][0]["registry_id"]
        sections[section]["indicators"].append(
            {
                "id": concepts.get(slug, slug),
                "label": ref["label"],
                "source_ids": [source],
                "metric_id": ref["metric_id"],
                "synthesis": ref["definition"],
                "gap_note": (
                    "Historical assembly authority, membership and exclusions remain documented separately in this research area."
                    if slug in VDEM
                    else "Coverage is limited to source polities and dated studies. Unknown and source-inferred codes remain visible."
                ),
                "products": [
                    {
                        "source_id": source,
                        "metric_ids": [ref["metric_id"]],
                        "release_ids": [],
                        "dataset_ids": [],
                        "acquired": True,
                        "role": ref["definition"],
                    }
                ],
            }
        )
    # Local leader selection is genuinely observed for some ethnographic samples.
    target = next(
        i
        for i in sections["participation"]["indicators"]
        if i["id"] == "participatory_selection"
    )
    ref = refs["condition:ea072"]
    sid = ref["sources"][0]["registry_id"]
    if sid not in target["source_ids"]:
        target["source_ids"].append(sid)
        target["products"].append(
            {
                "source_id": sid,
                "metric_ids": [ref["metric_id"]],
                "dataset_ids": [],
                "release_ids": [],
                "acquired": True,
                "role": "Selection of local headmen at the documented ethnographic focal date. Assembly membership remains a separate gap.",
            }
        )
