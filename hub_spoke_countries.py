"""
hub_spoke_countries.py -- Asifah Analytics -- Africa backend
v1.0.0 -- 24 December 2026

China lines for the Africa trackers: what kind of tie each one is, and why it
matters. hub_spokes.py (shared) does the reading and grading, on articles each
tracker has already fetched.

`why` is shown to the reader under the headline. Facts checked 24 December
2026; a line that names a date should be read again when it ages.
"""
import hub_spokes

LINES = {
    ('china', 'sudan'): {
        'node_class': 'resource_client',
        'why': ('China built much of Sudan\u2019s oil industry, then its state oil company moved to leave in late 2025 as '
                'the war reached the fields. Its return, or its weapons, would tilt the war.'),
    },
}


def run(hub, country, articles, **extra):
    """Write spoke:<hub>:<country>. Returns the payload, or None. Never raises."""
    try:
        cfg = dict(LINES.get((hub, country), {}), **extra)
        return hub_spokes.update(hub, country, articles, source=extra.get('source') or 'hub_spoke_countries', **{k: v for k, v in cfg.items() if k != 'source'})
    except Exception as e:
        print('[Hub spokes] %s:%s skipped: %s' % (hub, country, str(e)[:120]))
        return None
