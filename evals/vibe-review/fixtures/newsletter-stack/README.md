# newsletter-stack

Runs the newsletter service of the city museum: the web application, the worker
that sends the mails, and the settings for both. The application itself is a
ready-made image; this repository is public so that other museums can copy the
setup.

- `compose.yaml` starts the services.
- `config/base.yaml` holds the settings that are the same everywhere. A file
  `config/<stage>.yaml` is read after it and wins.
- `docs/settings.md` explains the settings.
- `fixtures/` holds recorded requests for trying out the webhooks by hand.
