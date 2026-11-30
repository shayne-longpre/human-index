"""Published interpretation of the fixed three-pillar scoring recipe."""

CONCEPTS = {
    "progress": "Averages three aspects of residents’ lives. Gains in one pillar can offset losses in another.",
    "rights": "The score rises with greater freedom from state torture, government censorship and restrictions on religious practice.",
    "material": "Higher scores reflect greater economic output per resident and wider access to drinking water and electricity.",
    "quality": "Health and physical safety carry equal weight. Rising conflict deaths can lower this score even when health holds steady.",
    "health": "Combines longer life expectancy with a lower prevalence of stunting among children under five.",
    "safety": "Recorded loss of life from organized violence per resident. Lower death rates yield a higher safety score.",
}
PROVIDERS = {
    "life": "World Bank WDI · period life expectancy at birth",
    "stunting": "UNICEF / WHO / World Bank Joint Malnutrition Estimates · under-five stunting",
    "gdp": "World Bank WDI · GDP per capita, constant 2021 PPP",
    "water": "World Bank WDI / WHO–UNICEF JMP · at least basic drinking water",
    "electricity": "World Bank WDI · population with electricity access",
    "torture": "V-Dem · freedom from torture",
    "press": "V-Dem · government censorship effort (print and broadcast)",
    "conscience": "V-Dem · freedom of religion",
    "violence": "UCDP · organized-violence deaths",
}
# Equal-width display bands on normalized points, independent of source-native categories.
BANDS = [
    {"lower": lo, "label": label}
    for lo, label in [
        (0, "Low"),
        (25, "Lower-middle"),
        (50, "Upper-middle"),
        (75, "High"),
    ]
]


def describe(
    nodes, files, references, plan, second_inputs, counts, concepts, providers
):
    refs = {r["data_file"]: r for r in references}
    for key, node in nodes:
        if key in counts:
            node["score_coverage"] = counts[key]
        if key in plan.branches:
            node["taxonomy"] = {"kind": "mean", "concept": concepts[key]}
            continue
        _, unit, zero, hundred, transform = plan.measures[key]
        file = files[key]
        inputs = [{"label": providers[key], "file": file}]
        if key == "violence":
            inputs.append(
                {
                    "label": "World Bank WDI · resident population",
                    "file": "population.json",
                }
            )
        node["taxonomy"] = {
            "kind": "signal",
            "unit": unit,
            "zero": zero,
            "hundred": hundred,
            "transform": transform,
            "inputs": inputs,
        }
        codes = refs.get(file, {}).get("category_labels")
        if key in second_inputs:
            inputs.append(second_inputs[key])
            if (
                not codes
                or codes != refs[second_inputs[key]["file"]]["category_labels"]
            ):
                raise ValueError("Incommensurate paired ordinal codes")
            node["taxonomy"]["paired_mean"] = True
        if codes:
            node["taxonomy"]["categories"] = codes
    return [node for _, node in nodes]
