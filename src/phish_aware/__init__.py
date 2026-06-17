"""phish-aware — GoPhish security awareness simulation toolkit.

Authorized phishing-awareness training tooling for Internee.pk. This package wraps the
GoPhish REST API, orchestrates training campaigns behind an authorization gate, analyzes
recipient interactions, and renders a security awareness report.

It is *defensive* tooling: it never stores real credentials and refuses to launch a live
campaign without a signed-off authorization record.
"""

__version__ = "1.0.0"

__all__ = ["__version__"]
