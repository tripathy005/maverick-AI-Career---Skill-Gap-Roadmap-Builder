# Gunicorn loads this file automatically from the working directory (Render root directory: backend).
# Command-line flags in the Render start command override these values.

# Assessment generation waits on the AI provider for up to ASSESSMENT_GENERATION_TIMEOUT_SECONDS
# (default 90). Gunicorn's default 30-second worker timeout would kill those requests.
timeout = 120
