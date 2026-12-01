"""Tjänstelagrets operationer – registreras i standardregistret när paketet importeras.

Vad agenter får göra med dem står i services/access_register.yaml.
"""

from services.operations import (  # noqa: F401
    actuarial_analysis,
    capital_buffer,
    capital_ledger,
    cases,
    corrections,
    death_reports,
    employers,
    enrollment,
    insured,
    insured_listing,
    invoices,
    journal,
    management,
    month_close,
    payments,
    payout_orders,
    payout_plans,
    pension_claims,
    pension_desk,
    persons,
    policies,
    portfolio_impact,
    premium_basis,
    premium_export,
    premium_month,
    premiums,
    product_parameters,
    product_report_data,
    salary,
    salary_files,
    valuation_bases,
    valuations,
)
