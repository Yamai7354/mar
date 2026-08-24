"""Adapters translate between generic runtime interfaces and specific
external systems (KGK, FastAPI, model SDKs, ...). Only adapter modules are
allowed to import the corresponding external package — core runtime modules
must not. See AR-020 for the automated boundary tests that enforce this.
"""
