"""Point d'entrée de l'application Dash."""
from __future__ import annotations

from dash import Dash

import config
from ui.callbacks import register_callbacks
from ui.layout import build_layout

app = Dash(__name__)
app.title = "Température vs historique"
app.layout = build_layout()
register_callbacks(app)

# Exposé pour un serveur WSGI (gunicorn) en production/Docker.
server = app.server

if __name__ == "__main__":
    app.run(host=config.DASH_HOST, port=config.DASH_PORT, debug=config.DASH_DEBUG)
