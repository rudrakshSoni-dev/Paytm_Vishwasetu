# ruff: noqa: E501  (prose summaries and source URLs)
"""Curated regulatory reference data. Each row cites its source and was reviewed on LAST_REVIEWED.

These are reference summaries for a hackathon prototype, not legal or tax advice. Agents may only
quote rules by id from this table; anything not covered here must be referred to an AD bank / adviser.
`verify_with_ad_bank=True` marks rows whose figures could not be confirmed against an enacted
official text at review time (or that change often) — the UI shows them with a "verify" flag.
"""

from datetime import date
from typing import Any

LAST_REVIEWED = date(2026, 12, 15)

RULES: list[dict[str, Any]] = [
    # ------------------------------------------------------------------ India: outward remittances
    {
        "id": "IN-LRS-LIMIT",
        "jurisdiction": "IN",
        "category": "remittance",
        "title": "Liberalised Remittance Scheme (LRS) annual limit",
        "summary": (
            "Resident individuals may remit up to USD 250,000 per financial year (April–March) under "
            "LRS for permitted current or capital account transactions, or a combination. Amounts above "
            "this need prior RBI approval. Not available to corporates, firms, HUFs or trusts."
        ),
        "parameters": {"limit_usd": "250000", "period": "financial_year", "fy_start_month": 4},
        "source_name": "RBI Master Direction – Liberalised Remittance Scheme (LRS)",
        "source_url": "https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=10192",
        "effective_from": None,
        "verify_with_ad_bank": False,
    },
    {
        "id": "IN-TCS-LRS",
        "jurisdiction": "IN",
        "category": "tax",
        "title": "Tax Collected at Source (TCS) on LRS remittances",
        "summary": (
            "TCS applies to the part of cumulative LRS remittances in a financial year above INR 10 lakh. "
            "Education financed by a loan from a specified financial institution: nil. Self-funded "
            "education and medical treatment: 2% above INR 10 lakh (Union Budget 2026 proposal effective "
            "1 April 2026, reduced from 5%). Overseas tour packages: 2% with no threshold (Budget 2026). "
            "Other purposes: 20% above INR 10 lakh. TCS is creditable against income-tax liability. "
            "The 2% rates are from the Budget 2026 announcement; enactment wording was not confirmed at "
            "review — verify with your AD bank."
        ),
        "parameters": {
            "threshold_inr": "1000000",
            "rates_pct": {
                "education_loan": "0",
                "education": "2",
                "medical": "2",
                "overseas_tour": "2",
                "other": "20",
            },
            "no_threshold_purposes": ["overseas_tour"],
            "previous_rates_pct": {"education": "5", "medical": "5"},
        },
        "source_name": "Union Budget 2026-27 – Tax reform document (indiabudget.gov.in)",
        "source_url": "https://www.indiabudget.gov.in/doc/taxreform.pdf",
        "effective_from": date(2026, 4, 1),
        "verify_with_ad_bank": True,
    },
    {
        "id": "IN-GST-FX-CONVERSION",
        "jurisdiction": "IN",
        "category": "tax",
        "title": "GST on currency conversion (value of supply, slab method)",
        "summary": (
            "Under CGST Rule 32(2)(b) the taxable value of currency conversion is: 1% of the gross amount "
            "up to INR 1,00,000 (minimum INR 250); INR 1,000 + 0.5% of the amount above INR 1,00,000 up to "
            "INR 10,00,000; INR 5,500 + 0.1% above INR 10,00,000, capped at INR 60,000. GST at 18% applies "
            "to that value. A dealer may instead use the RBI-reference-rate method (Rule 32(2)(a)); quotes "
            "here assume the slab method."
        ),
        "parameters": {
            "gst_rate_pct": "18",
            "slabs": [
                {
                    "upto_inr": "100000",
                    "base_value_inr": "0",
                    "rate_pct": "1",
                    "over_inr": "0",
                    "min_value_inr": "250",
                },
                {
                    "upto_inr": "1000000",
                    "base_value_inr": "1000",
                    "rate_pct": "0.5",
                    "over_inr": "100000",
                },
                {
                    "upto_inr": None,
                    "base_value_inr": "5500",
                    "rate_pct": "0.1",
                    "over_inr": "1000000",
                    "max_value_inr": "60000",
                },
            ],
        },
        "source_name": "CBIC – CGST Valuation Rules, Rule 32",
        "source_url": "https://cbic-gst.gov.in/valuation-rules.html",
        "effective_from": date(2017, 7, 1),
        "verify_with_ad_bank": False,
    },
    {
        "id": "IN-FORM-A2",
        "jurisdiction": "IN",
        "category": "documentation",
        "title": "Form A2 for LRS remittances",
        "summary": (
            "Resident individuals remitting under LRS submit Form A2 (application-cum-declaration) to the "
            "Authorised Dealer bank along with the purpose and supporting documents (e.g. university fee "
            "invoice/offer letter for education). Your PAN is mandatory for LRS remittances."
        ),
        "parameters": {"applies_to_schemes": ["lrs"], "pan_required": True},
        "source_name": "RBI Master Direction – Liberalised Remittance Scheme (LRS)",
        "source_url": "https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=10192",
        "effective_from": None,
        "verify_with_ad_bank": False,
    },
    {
        "id": "IN-15CA-15CB",
        "jurisdiction": "IN",
        "category": "documentation",
        "title": "Forms 15CA / 15CB for remittances to non-residents",
        "summary": (
            "A person paying a non-resident a sum chargeable to Indian tax files Form 15CA before the "
            "remittance. Up to INR 5 lakh in a financial year: Part A only. Above INR 5 lakh: Part C plus a "
            "chartered accountant's Form 15CB (or Part B where an Assessing Officer order/certificate "
            "exists). Many purposes are exempt under the specified list. Rule 37BB is being renumbered "
            "under the Income-tax Act 2025 / Rules 2026 — verify current thresholds with your AD bank or CA."
        ),
        "parameters": {"part_a_threshold_inr": "500000"},
        "source_name": "Income Tax Department – Rule 37BB",
        "source_url": "https://www.incometaxindia.gov.in/w/rule-37bb",
        "effective_from": None,
        "verify_with_ad_bank": True,
    },
    # ------------------------------------------------------------------ India: NRI accounts & tax
    {
        "id": "IN-NRO-REPATRIATION",
        "jurisdiction": "IN",
        "category": "remittance",
        "title": "NRO account repatriation limit",
        "summary": (
            "NRIs/PIOs may remit NRO balances abroad up to USD 1 million per financial year (April–March), "
            "subject to the FEM (Remittance of Assets) Regulations 2016 and tax compliance (typically Forms "
            "15CA/15CB). Transfers from NRO to NRE count within this limit. Current income (rent, interest, "
            "dividends) is repatriable. Unused limit does not carry forward."
        ),
        "parameters": {"limit_usd": "1000000", "period": "financial_year"},
        "source_name": "RBI FAQ – Accounts in India by Non-residents",
        "source_url": "https://rbi.org.in/Scripts/FAQView.aspx?Id=52",
        "effective_from": None,
        "verify_with_ad_bank": False,
    },
    {
        "id": "IN-NRE-NRO-TAX",
        "jurisdiction": "IN",
        "category": "tax",
        "title": "Taxation of NRE vs NRO account interest",
        "summary": (
            "Interest on NRE account balances is exempt from Indian income tax for a person resident "
            "outside India (Sec. 10(4)(ii) of the 1961 Act; carried into the Income-tax Act 2025). NRO "
            "interest is taxable in India with TDS at 30% plus surcharge and cess; treaty (DTAA) rates may "
            "apply with a Tax Residency Certificate and the prescribed form."
        ),
        "parameters": {"nre_interest_taxable": False, "nro_tds_base_pct": "30"},
        "source_name": "Income Tax Department – Is income earned in NRE and NRO accounts taxable?",
        "source_url": "https://www.incometaxindia.gov.in/w/is-income-earned-in-nre-and-nro-accounts-taxable-in-the-hands-of-nris-",
        "effective_from": None,
        "verify_with_ad_bank": False,
    },
    {
        "id": "IN-TAX-RESIDENCY",
        "jurisdiction": "IN",
        "category": "tax",
        "title": "Indian tax residency (days of stay)",
        "summary": (
            "An individual is resident in India for a tax year if in India for 182 days or more, or 60 days "
            "or more in the year and 365 days or more in the preceding four years. For Indian citizens/PIOs "
            "visiting India, the 60-day limb becomes 182 days — or 120 days if Indian-source income exceeds "
            "INR 15 lakh. An Indian citizen not liable to tax in any other country with Indian-source "
            "income above INR 15 lakh is deemed resident (typically 'not ordinarily resident'). Confirm "
            "status labels with a tax adviser."
        ),
        "parameters": {
            "primary_days": 182,
            "secondary_days": 60,
            "lookback_days": 365,
            "lookback_years": 4,
            "visiting_citizen_secondary_days": 182,
            "visiting_citizen_high_income_days": 120,
            "high_income_threshold_inr": "1500000",
        },
        "source_name": "Income Tax Department – Residence in India for the purpose of the Income-tax Act",
        "source_url": "https://www.incometaxindia.gov.in/w/residential-status-in-india/residence-in-india-for-the-purpose-of-the-income-tax-act",
        "effective_from": None,
        "verify_with_ad_bank": False,
    },
    # ------------------------------------------------------------------ Destination: student work rules
    {
        "id": "US-F1-WORK",
        "jurisdiction": "US",
        "category": "student_work",
        "title": "F-1 students: on-campus work limit",
        "summary": (
            "F-1 students may work on campus up to 20 hours per week while school is in session (all "
            "on-campus jobs combined) and full-time during official breaks. Off-campus work requires "
            "specific authorisation (CPT/OPT etc.). Confirm with your DSO."
        ),
        "parameters": {"hours_per_week_in_session": 20, "breaks": "full_time"},
        "source_name": "U.S. ICE – SEVP Employment",
        "source_url": "https://www.ice.gov/sevis/employment",
        "effective_from": None,
        "verify_with_ad_bank": False,
    },
    {
        "id": "GB-STUDENT-WORK",
        "jurisdiction": "GB",
        "category": "student_work",
        "title": "UK Student visa: term-time work limit",
        "summary": (
            "Student visa holders studying at degree level (RQF 6 / SCQF 9) or above may work up to 20 hours "
            "per week in term time; below degree level, 10 hours. Full-time work is generally allowed in "
            "official vacations. Your permitted hours are shown on your visa/eVisa."
        ),
        "parameters": {"hours_per_week_degree": 20, "hours_per_week_below_degree": 10},
        "source_name": "UKCISA – Student work (summary of UK Immigration Rules)",
        "source_url": "https://www.ukcisa.org.uk/Information--Advice/Working/Student-work",
        "effective_from": None,
        "verify_with_ad_bank": False,
    },
    {
        "id": "CA-STUDENT-WORK",
        "jurisdiction": "CA",
        "category": "student_work",
        "title": "Canada: off-campus work limit for international students",
        "summary": (
            "Eligible study-permit holders may work off campus up to 24 hours per week during academic "
            "terms and unlimited hours during scheduled breaks. Exceeding the limit violates study-permit "
            "conditions."
        ),
        "parameters": {"hours_per_week_in_session": 24, "breaks": "unlimited"},
        "source_name": "IRCC – Work off campus as an international student",
        "source_url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/study-canada/work/work-off-campus.html",
        "effective_from": date(2024, 11, 15),
        "verify_with_ad_bank": False,
    },
    {
        "id": "AU-STUDENT-WORK",
        "jurisdiction": "AU",
        "category": "student_work",
        "title": "Australia: student visa work limit",
        "summary": (
            "Student visa holders may work up to 48 hours per fortnight while their course is in session "
            "and unlimited hours during official course breaks. Work that is a registered part of the course "
            "and research master's/doctoral students are treated differently. Check your conditions in VEVO."
        ),
        "parameters": {"hours_per_fortnight_in_session": 48, "breaks": "unlimited"},
        "source_name": "Study Australia (Australian Government) – Work hours limit for student visa holders",
        "source_url": "https://www.studyaustralia.gov.au/en_in/tools-and-resources/news/work-hours-limit-for-student-visa-holders-to-be-re-introduced",
        "effective_from": date(2023, 7, 1),
        "verify_with_ad_bank": False,
    },
    {
        "id": "DE-STUDENT-WORK",
        "jurisdiction": "DE",
        "category": "student_work",
        "title": "Germany: work limit for non-EU students",
        "summary": (
            "Non-EU students may work up to 140 full days or 280 half days per year without Federal "
            "Employment Agency approval (a half day is up to 4 hours). University student-assistant jobs "
            "and mandatory internships are generally not counted. Check your residence permit."
        ),
        "parameters": {
            "full_days_per_year": 140,
            "half_days_per_year": 280,
            "half_day_max_hours": 4,
        },
        "source_name": "Make it in Germany (Federal Government portal) – Study and work",
        "source_url": "https://www.make-it-in-germany.com/en/study-vocational-training/studies-in-germany/work",
        "effective_from": None,
        "verify_with_ad_bank": False,
    },
    {
        "id": "AE-PERSONAL-TAX",
        "jurisdiction": "AE",
        "category": "tax",
        "title": "UAE: no personal income tax on employment income",
        "summary": (
            "The UAE levies no personal income tax on salaries or other employment income. Corporate Tax "
            "reaches natural persons only for income from a business activity conducted in the UAE (Cabinet "
            "Decision No. 49 of 2023). For NRIs in the UAE, Indian tax residency (IN-TAX-RESIDENCY) still "
            "determines what is taxable in India. Student work rules in the UAE depend on the free-zone/"
            "university permit and were not verified."
        ),
        "parameters": {"personal_income_tax": False},
        "source_name": "UAE Ministry of Finance – Corporate Tax",
        "source_url": "https://mof.gov.ae/corporate-tax/",
        "effective_from": date(2023, 6, 1),
        "verify_with_ad_bank": True,
    },
]

for _r in RULES:
    _r["last_reviewed"] = LAST_REVIEWED
